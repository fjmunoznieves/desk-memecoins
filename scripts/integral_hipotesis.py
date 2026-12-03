"""Integral 3-dic (4): cada consenso contra estrategias/hipótesis, consensos, A, escaneo, filtros, creador, temática y frentes.
Frente 2 (variante A, MC 100-150k, cae -30 % y rebota +10 %, TP +50 / stop -25) y Frente 1 (Fib+A aprox. con velas 1 min:
tras x2 desde el mínimo, toca 0,382-0,618 con compra A en los 5 min previos; sin filtro de ticks al alza) simulados en velas GT."""
import json, csv, glob, collections, statistics as st, datetime as dt, io, contextlib, re, bisect
C = json.load(open("datos/estudios/integral/consensos_gt.json"))
V = json.load(open("datos/estudios/integral/velas_cons.json"))
INFO = json.load(open("datos/estudios/integral/dex_info.json"))
F = {f"{r['tok']}|{r['ts']}": r for r in json.load(open("datos/estudios/integral/ganadores_filas.json"))}
RC = json.load(open("datos/estudios/integral/rugcheck.json"))
toks = {c[0] for c in C}
HIP = ["h25", "h27", "h29", "h31", "h31p", "h31s", "h33", "h34", "h34rt"]   # H22/H23/H24/H28/H32 apagadas: no se usan
hip = collections.defaultdict(list)
for h in HIP:
    for r in csv.DictReader(open(f"datos/{h}_sombra.tsv"), delimiter="\t"):
        if r["token"] in toks: hip[r["token"]].append((h.upper(), int(r["ts"])))
for fn, lab in (("h16_resurrecciones", "H16"), ("h21_consenso", "H21"), ("watchlist_compras", "watchlist")):
    for r in csv.DictReader(open(f"datos/{fn}.tsv"), delimiter="\t"):
        if r["token"] in toks: hip[r["token"]].append((lab, int(float(r["ts"]))))
seg = collections.defaultdict(list)
acomp = collections.defaultdict(list)
for r in csv.DictReader(open("datos/seguimiento.tsv"), delimiter="\t"):
    if r["token"] in toks:
        m = re.search(r"(\d+) operadores", r["nota"]); seg[r["token"]].append((int(r["ts"]), int(m.group(1)) if m else 0))
        for w in r["billeteras"].split(","):
            if w: acomp[r["token"]].append((int(r["ts"]), w, 0.0))
for r in csv.DictReader(open("datos/consenso_A_compras.tsv"), delimiter="\t"):
    if r["token"] in toks: acomp[r["token"]].append((int(r["ts"]), r["billetera"], float(r["sol_gastado"] or 0)))
# compras A vistas por la escucha (precisas al segundo), por pool
pool_tok = {c[5]: c[0] for c in C}
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] == "A_compra" and r["clave"] in pool_tok:
            try: acomp[pool_tok[r["clave"]]].append((int(float(r["recv_ts"])), r["billetera"], float(r["sol"] or 0)))
            except ValueError: pass
esc = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["token"] in toks and r["token"] not in esc: esc[r["token"]] = (int(r["ts"]), r["fallos"], r["banda"])
somb = {}
for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t"):
    if r["direccion"] in toks and r["direccion"] not in somb: somb[r["direccion"]] = (r["fallos"], r["estado"], r["sim_pct"])
# creadores del historial del año
crea = collections.defaultdict(list)
for r in csv.DictReader(open("datos/estudios/creadores/creadores.tsv"), delimiter="\t"):
    if r["creador"]: crea[r["creador"]].append((r["token"], float(r["mc_max"] or 0)))
# temática: tema del token y tema líder de los 3 días previos (estudio meta 3-dic)
with contextlib.redirect_stdout(io.StringIO()): exec(open("scripts/meta_estudio.py").read(), g := {})
_, _, hist = g["prueba"](14, 3); lider = {d: b for d, b, l in hist}
NOM = g["NOM"]; temas = g["temas"]
def sim_tpsl(vel, t0, p0, tp=0.5, sl=0.25):
    for c in vel:
        if c[0] <= t0: continue
        if c[3] <= p0 * (1 - sl): return (1 - sl)
        if c[2] >= p0 * (1 + tp): return (1 + tp)
    return vel[-1][4] / p0 if vel else 1
def frente2(vel, sup, ts):
    if not sup: return None
    mx = None
    for c in vel:
        if c[0] < ts: continue
        mc = c[4] * sup
        if not (100e3 <= mc <= 150e3): mx = None; continue
        mx = max(mx or c[2], c[2]); lo = getattr(frente2, "lo", None)
        if c[4] <= mx * 0.70:
            frente2.lo = min(frente2.lo, c[3]) if lo else c[3]
        if getattr(frente2, "lo", None) and c[4] >= frente2.lo * 1.10:
            p0 = c[4]; frente2.lo = None
            return dict(t=c[0], mc=mc, mult=sim_tpsl(vel, c[0], p0))
    frente2.lo = None
    return None
def frente1(vel, ts, abuys):
    lo = None; hi = None
    for c in vel:
        if c[0] < ts - 3600: continue
        lo = c[3] if lo is None else min(lo, c[3])
        if hi is None or c[2] > hi: hi = c[2]
        if hi >= 2 * lo and c[0] >= ts:
            z1, z2 = hi - 0.618 * (hi - lo), hi - 0.382 * (hi - lo)
            if c[3] <= z2 and c[4] >= z1 and any(c[0] - 300 <= t <= c[0] + 60 for t in abuys):
                p0 = c[4]; mx = p0
                for d in vel:
                    if d[0] <= c[0]: continue
                    if d[3] <= max(mx * 0.80, p0 * 0.85): return dict(t=c[0], mult=max(mx * 0.80, p0 * 0.85) / p0)
                    mx = max(mx, d[2])
                return dict(t=c[0], mult=vel[-1][4] / p0)
    return None
rows = []
for tok, ts, sym, t30, mxs, pool, pr in C:
    k = f"{tok}|{ts}"; f = F.get(k)
    if not f or k not in V: continue
    vel = [tuple(x) for x in V[k]["m1"]] + [tuple(x) for x in V[k]["m15"] if x[0] > (V[k]["m1"][-1][0] if V[k]["m1"] else 0)]
    sup = INFO.get(tok, {}).get("sup"); rc = RC.get(tok) or {}
    ab = sorted(acomp.get(tok, []))
    cr = rc.get("creator")
    nm = NOM.get(tok) or ["", sym]; tem = temas(f"{nm[0]} {nm[1]} {sym}")
    d = dt.datetime.fromtimestamp(ts, dt.UTC).date(); ld = lider.get(d) or lider.get(d - dt.timedelta(days=1))
    f2 = frente2(vel, sup, ts); f1 = frente1(vel, ts, [t for t, w, s in ab])
    H = sorted(hip.get(tok, []), key=lambda x: x[1])
    rows.append(dict(tok=tok, sym=sym, ts=ts, g=f["g"], usd=f["usd"], mx24=f["mx24"], hora_bog=(dt.datetime.fromtimestamp(ts, dt.UTC).hour - 5) % 24,
        soc=f.get("soc"), web=f.get("web"), dex=f.get("dex"),
        n_cons=len(seg.get(tok, [])), max_oper=max([o for t, o in seg.get(tok, [])] or [0]),
        nA_antes=len({w for t, w, s in ab if t <= ts + 5}), nA_total=len({w for t, w, s in ab}), solA_antes=round(sum(s for t, w, s in ab if t <= ts + 5), 2),
        hip_antes=sorted({h for h, t in H if t <= ts + 60}), hip_despues=sorted({h for h, t in H if t > ts + 60}),
        escaneo=esc.get(tok), filtros_sombra=somb.get(tok),
        creador=cr, launchpad=(rc.get("launchpad") or {}).get("name") if isinstance(rc.get("launchpad"), dict) else rc.get("launchpad") or rc.get("deployPlatform"),
        creador_tokens=len(rc.get("creatorTokens") or []), creador_hist=crea.get(cr, []), holders_hoy=rc.get("totalHolders"), top10=rc.get("top10"), insiders=rc.get("insiders"),
        tema=tem, lider_dia=ld, en_tema=bool(ld and ld in tem),
        f2=f2, f1=f1))
json.dump(rows, open("datos/estudios/integral/hipotesis.json", "w"), default=str)
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
G = [r for r in rows if r["g"]]; P = [r for r in rows if not r["g"]]
pct = lambda L, fn: f"{sum(1 for r in L if fn(r))}/{len(L)} ({sum(1 for r in L if fn(r))/max(len(L),1)*100:.0f} %)"
p(f"Consensos analizados {len(rows)}: ganadores {len(G)}, perdedores {len(P)}")
for lab, fn in (("con 2+ A antes de entrar", lambda r: r["nA_antes"] >= 2), ("con 3+ A antes", lambda r: r["nA_antes"] >= 3), ("sin A registrada antes", lambda r: r["nA_antes"] == 0),
                ("más de 1 consenso", lambda r: r["n_cons"] > 1), ("alguna hipótesis ANTES de nuestra entrada", lambda r: r["hip_antes"]), ("alguna hipótesis DESPUÉS", lambda r: r["hip_despues"]),
                ("visto por el escaneo", lambda r: r["escaneo"]), ("con redes sociales", lambda r: (r["soc"] or 0) > 0), ("con web", lambda r: (r["web"] or 0) > 0),
                ("creador con otros tokens (RugCheck)", lambda r: r["creador_tokens"] > 0), ("creador en el historial del año", lambda r: r["creador_hist"]),
                ("nombre en la temática líder del día", lambda r: r["en_tema"]), ("frente 2 habría entrado", lambda r: r["f2"]), ("frente 1 (aprox.) habría entrado", lambda r: r["f1"]),
                ("hora Bogotá 6-12", lambda r: 6 <= r["hora_bog"] < 12), ("hora Bogotá 12-18", lambda r: 12 <= r["hora_bog"] < 18), ("hora Bogotá 18-24", lambda r: 18 <= r["hora_bog"]), ("hora Bogotá 0-6", lambda r: r["hora_bog"] < 6)):
    p(f"  {lab:42s} G {pct(G, fn):>14}   P {pct(P, fn):>14}")
tg = collections.Counter(t for r in G for t in r["tema"]); tq = collections.Counter(t for r in P for t in r["tema"])
p("  tema del nombre (G / P):", ", ".join(f"{h} {tg[h]}/{tq[h]}" for h in sorted(set(tg) | set(tq), key=lambda h: -(tg[h] + tq[h]))))
p("  con tema líder disponible (14 d, historial del año):", sum(1 for r in rows if r["lider_dia"]), "de", len(rows))
hc = collections.Counter(h for r in G for h in r["hip_antes"]); hp = collections.Counter(h for r in P for h in r["hip_antes"])
p("  hipótesis antes de entrar (G / P):", ", ".join(f"{h} {hc[h]}/{hp[h]}" for h in sorted(set(hc) | set(hp))))
lp = collections.Counter(r["launchpad"] for r in G); lq = collections.Counter(r["launchpad"] for r in P)
p("  plataforma (G / P):", ", ".join(f"{h} {lp[h]}/{lq[h]}" for h in sorted(set(lp) | set(lq), key=str)))
fs = collections.Counter((r["filtros_sombra"] or ("sin fila",))[0] for r in G); fq = collections.Counter((r["filtros_sombra"] or ("sin fila",))[0] for r in P)
p("  filtro del escaneo que lo frenó (G / P):", ", ".join(f"{h} {fs[h]}/{fq[h]}" for h in sorted(set(fs) | set(fq), key=lambda h: -(fs[h] + fq[h]))[:10]))
for lab, key in (("Frente 2", "f2"), ("Frente 1 aprox.", "f1")):
    E = [r for r in rows if r[key]]
    if E:
        us = [20 * r[key]["mult"] * 0.94 - 20 for r in E]
        p(f"  {lab}: {len(E)} entradas en estos consensos, ganan {sum(u > 0 for u in us)}, suma {sum(us):+.1f} USD sin tope; en ganadores {sum(1 for r in E if r['g'])}, en perdedores {sum(1 for r in E if not r['g'])}")
p("")
p("GANADORES uno por uno")
for r in sorted(G, key=lambda r: -r["usd"]):
    p(f"- {r['sym']} | {r['tok']} | solana | https://dexscreener.com/solana/{r['tok']}")
    p(f"    USD {r['usd']:+.1f}, pico x{r['mx24']:.1f} | hora Bogotá {r['hora_bog']}h | {r['launchpad'] or r['dex']} | redes {r['soc']} web {r['web']} | consensos {r['n_cons']} (máx {r['max_oper']} operadores) | A antes {r['nA_antes']} ({r['solA_antes']} SOL), A total {r['nA_total']}")
    p(f"    hipótesis antes: {','.join(r['hip_antes']) or 'ninguna'} | después: {','.join(r['hip_despues']) or 'ninguna'} | escaneo: {'sí, banda ' + r['escaneo'][2] + ', filtros ' + (r['escaneo'][1] or 'ninguno') if r['escaneo'] else 'no lo vio'}")
    p(f"    creador {r['creador']} ({r['creador_tokens']} tokens según RugCheck; en historial del año: {len(r['creador_hist'])} tokens, mejor MC {max([m for t, m in r['creador_hist']] or [0])/1e3:.0f}k) | holders hoy {r['holders_hoy']} | top10 {r['top10'] and round(r['top10'])} %")
    p(f"    tema {','.join(r['tema'])} | líder del día {r['lider_dia']} | frente 2: {'entró, x%.2f' % r['f2']['mult'] if r['f2'] else 'no'} | frente 1 aprox.: {'entró, x%.2f' % r['f1']['mult'] if r['f1'] else 'no'}")
open("datos/estudios/integral/hipotesis_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out)[:7000])
