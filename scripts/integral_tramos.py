"""Integral 3-dic (3): plata que entró por tramo de 50k de MC y holders nuevos por minuto, desde las filas 'min' de la escucha
(compradores, vendedores, SOL comprado/vendido reales del decodificador). MC = precio GT del minuto x supply (DexScreener).
Cobertura: solo pools que la escucha siguió. 'nuevos' = billeteras que la escucha ve comprar por primera vez en el turno (aprox. holders nuevos)."""
import json, csv, glob, bisect, statistics as st, collections, datetime as dt
C = json.load(open("datos/estudios/integral/consensos_gt.json"))
V = json.load(open("datos/estudios/integral/velas_cons.json"))
PV = json.load(open("datos/estudios/integral/previas_60m.json"))
INFO = json.load(open("datos/estudios/integral/dex_info.json"))
F = {f"{r['tok']}|{r['ts']}": r for r in json.load(open("datos/estudios/integral/ganadores_filas.json"))}
solp = sorted((p["timestamp"], p["price"]) for p in json.load(open("datos/estudios/temperatura/sol_precio.json"))["coins"]["coingecko:solana"]["prices"])
def sol_usd(t):
    i = bisect.bisect_right([x[0] for x in solp], t) - 1; return solp[max(i, 0)][1]
pools = {}
for tok, ts, sym, t30, mx, pool, pr in C: pools.setdefault(pool, []).append((tok, ts, sym))
M = collections.defaultdict(list)   # pool -> [(t, sc, sv, nc, nv, nuevos)]
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] != "min" or r["clave"] not in pools: continue
        try:
            kv = dict(x.split("=") for x in r["firma"].split(";"))
            M[r["clave"]].append((float(r["recv_ts"]) - 60, float(r["sol"] or 0), float(kv["sv"]), int(kv["nc"]), int(kv["nv"]), int(kv["nuevos"])))
        except Exception: continue
B = 50000
res = []
for tok, ts, sym, t30, mx, pool, pr in C:
    k = f"{tok}|{ts}"; f = F.get(k); sup = INFO.get(tok, {}).get("sup")
    if not f or not sup or k not in V: continue
    vel = sorted({tuple(c) for c in (PV.get(k) or []) + [tuple(x) for x in V[k]["m1"]]})
    if not vel: continue
    tv = [c[0] for c in vel]
    def mc(t):
        i = bisect.bisect_right(tv, t) - 1
        return vel[i][4] * sup if i >= 0 else None
    mm = sorted(x for x in M.get(pool, []) if ts - 3 * 3600 <= x[0] <= ts + 24 * 3600)
    techo = max([c[2] * sup for c in vel if ts <= c[0] <= ts + 86400] or [0])
    bandas = collections.defaultdict(lambda: dict(c=0.0, v=0.0, min=0, nuevos=0, comp=0, antes=0.0, desp=0.0))
    curva = {}
    for t, sc, sv, nc, nv, nu in mm:
        m = mc(t)
        if m is None: continue
        su = sol_usd(t); b = int(m // B)
        x = bandas[b]; x["c"] += sc * su; x["v"] += sv * su; x["min"] += 1; x["nuevos"] += nu; x["comp"] += nc
        if t < ts: x["antes"] += (sc - sv) * su
        else: x["desp"] += (sc - sv) * su
    def ventana(a, b):
        L = [x for x in mm if ts + a * 60 <= x[0] < ts + b * 60]
        return dict(neto=sum((x[1] - x[2]) * sol_usd(x[0]) for x in L), compra=sum(x[1] * sol_usd(x[0]) for x in L),
                    nuevos=sum(x[5] for x in L), compradores=sum(x[3] for x in L), vendedores=sum(x[4] for x in L), min=len(L))
    res.append(dict(tok=tok, sym=sym, ts=ts, g=f["g"], usd=f["usd"], mx24=f["mx24"], mc_ent=mc(ts), techo=techo, cubierto=bool(mm),
                    min_antes=sum(1 for x in mm if x[0] < ts), min_desp=sum(1 for x in mm if x[0] >= ts),
                    bandas={b: {kk: round(vv, 1) for kk, vv in x.items()} for b, x in sorted(bandas.items())},
                    w={f"{a}_{b}": ventana(a, b) for a, b in ((-60, -15), (-15, -5), (-5, 0), (0, 5), (5, 15), (15, 60))}))
json.dump(res, open("datos/estudios/integral/tramos.json", "w"))
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
cub = [r for r in res if r["cubierto"]]
G = [r for r in cub if r["g"]]; P = [r for r in cub if not r["g"]]
p(f"Consensos con MC y velas: {len(res)} | con filas por minuto de la escucha: {len(cub)} (ganadores {len(G)}, perdedores {len(P)}) | min antes de la entrada mediana {st.median([r['min_antes'] for r in cub]) if cub else '-'}, después {st.median([r['min_desp'] for r in cub]) if cub else '-'}")
p("")
p("A) Ventanas alrededor de NUESTRA entrada (USD netos = compras - ventas; nuevos = billeteras nuevas; medianas G vs P)")
for w in ("-60_-15", "-15_-5", "-5_0", "0_5", "5_15", "15_60"):
    def md(L, key):
        v = [r["w"][w][key] for r in L if r["w"][w]["min"] > 0]; return (round(st.median(v)), len(v)) if v else ("-", 0)
    p(f"  {w:>8} min | neto G {md(G,'neto')[0]:>7} P {md(P,'neto')[0]:>7} | compra G {md(G,'compra')[0]:>7} P {md(P,'compra')[0]:>7} | nuevos G {md(G,'nuevos')[0]:>5} P {md(P,'nuevos')[0]:>5} | vendedores G {md(G,'vendedores')[0]:>5} P {md(P,'vendedores')[0]:>5} | n G {md(G,'neto')[1]} P {md(P,'neto')[1]}")
p("")
p("B) Por tramo de 50k de MC (todo el tiempo seguido, antes y después de la entrada): suma y mediana por token, G vs P")
tops = max([max(r["bandas"]) for r in cub if r["bandas"]] or [0])
for b in range(0, min(tops, 40) + 1):
    def agg(L):
        X = [r["bandas"][b] for r in L if b in r["bandas"]]
        if not X: return None
        return len(X), st.median(x["c"] - x["v"] for x in X), st.median(x["nuevos"] / max(x["min"], 1) for x in X), st.median(x["min"] for x in X)
    a, c = agg(G), agg(P)
    if not a and not c: continue
    fmt = lambda z: "n   0" if not z else f"n {z[0]:3d} neto med {z[1]:>7.0f} USD, nuevos/min {z[2]:4.1f}, min {z[3]:4.0f}"
    p(f"  {b*50:>5}-{(b+1)*50:<5}k | G {fmt(a)} | P {fmt(c)}")
p("")
p("C) Ganadores uno por uno: tramos que recorrió (neto USD / nuevos por min / minutos), MC de entrada y techo 24 h")
for r in sorted(G, key=lambda r: -r["usd"]):
    s = "; ".join(f"{b*50}-{(b+1)*50}k {x['c']-x['v']:+.0f}$ {x['nuevos']/max(x['min'],1):.1f}/min {x['min']}m" for b, x in r["bandas"].items())
    p(f"- {r['sym']} {r['tok']} | entrada MC {r['mc_ent'] and round(r['mc_ent']/1000)}k techo {round(r['techo']/1000)}k | USD {r['usd']:+.1f} | {s}")
open("datos/estudios/integral/tramos_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out)[:6000])
