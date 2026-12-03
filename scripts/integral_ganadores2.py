"""Integral 3-dic (2): análisis de TODOS los ganadores a precio GT, con velas previas reales (60 min antes).
Ganador = trail30 GT con 6 % costos > 0. Paper, estudio, no regla."""
import json, sys, statistics as st, datetime as dt, collections, csv, glob
sys.argv = ["x", "datos/estudios/integral/consensos_gt.json"]
exec(open("scripts/integral_sim.py").read().split("out = []")[0])
F = {f"{r['tok']}|{r['ts']}": r for r in json.load(open("datos/estudios/integral/ganadores_filas.json"))}
PV = json.load(open("datos/estudios/integral/previas_60m.json"))
INFO = json.load(open("datos/estudios/integral/dex_info.json"))
# billeteras del consenso (escucha C_consenso / A_compra en la hora previa)
pools = {x[5]: (x[0], x[1]) for x in json.load(open("datos/estudios/integral/consensos_gt.json"))}
cw = collections.defaultdict(set)
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] not in ("A_compra", "C_consenso"): continue
        k = pools.get(r["clave"])
        if not k: continue
        try: t = float(r["recv_ts"])
        except ValueError: continue
        if k[1] - 3600 <= t <= k[1] + 5: cw[k].add(r["billetera"][:6])
rows = []
for e in E:
    k = f"{e['tok']}|{e['ts']}"; f = F.get(k)
    if not f: continue
    t0, p0 = entrada(e, 0)
    t1, m, est = salir(e, t0, p0, "trail30")
    v24 = [c for c in e["vel"] if t0 <= c[0] <= t0 + 86400]
    pk = max(v24, key=lambda c: c[2]) if v24 else None
    pre = PV.get(k) or []
    pre = [c for c in pre if e["ts"] - 3660 <= c[0] < e["ts"]]
    def chg(mins):
        c = [x for x in pre if x[0] <= e["ts"] - mins * 60]
        return (p0 / c[-1][4] - 1) if c else None
    vol = lambda mins: sum(c[5] for c in pre if c[0] >= e["ts"] - mins * 60)
    lo60 = min([c[3] for c in pre] or [p0]); hi60 = max([c[2] for c in pre] or [p0])
    f.update(chg5=chg(5), chg15=chg(15), chg60=chg(60), vol5=vol(5), vol15=vol(15), vol60=vol(60), npre=len(pre),
             desde_min60=p0 / lo60 - 1, bajo_max60=p0 / hi60 - 1,
             t_pico_min=(pk[0] - t0) / 60 if pk else None, hold_min=(t1 - t0) / 60, mult=m, est=est,
             wallets=sorted(cw.get((e["tok"], e["ts"]), ())), name=INFO.get(e["tok"], {}).get("name"))
    rows.append(f)
json.dump(rows, open("datos/estudios/integral/ganadores_filas2.json", "w"), default=str)
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
G = sorted([r for r in rows if r["g"]], key=lambda r: -r["usd"]); P = [r for r in rows if not r["g"]]
bog = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone(dt.timedelta(hours=-5))).strftime("%d-%b %H:%M")
tot = sum(r["usd"] for r in G)
p(f"GANADORES trail30 a precio GT: {len(G)} de {len(rows)} | suman +{tot:.1f} USD (sin tope) | top3 = {sum(r['usd'] for r in G[:3]):.1f} ({sum(r['usd'] for r in G[:3])/tot*100:.0f} %) | perdedores suman {sum(r['usd'] for r in P):.1f}")
p("Ganancia por ganador: mediana", round(st.median(r["usd"] for r in G), 1), "| pérdida por perdedor: mediana", round(st.median(r["usd"] for r in P), 1))
p("")
p("UNO POR UNO (hora Bogotá; MC al entrar a precio GT; pico = máximo 24 h desde la entrada; salida trail30)")
for r in G:
    f = lambda x, d=0: "-" if x is None else (f"{x:.{d}f}")
    p(f"- {r['sym']} | {r['tok']} | solana | https://dexscreener.com/solana/{r['tok']}")
    p(f"    entrada {bog(r['ts'])} | USD {r['usd']:+.1f} (x{r['mult']:.2f}, {r['hold_min']:.0f} min{' abierta' if r['est'] else ''}) | pico x{r['mx24']:.1f} a los {f(r['t_pico_min'])} min"
      f" | MC {f(r['mc'] and r['mc']/1000)}k | edad par {f(r['age_h'],1)} h | {r['dex']} | redes {r['soc']} web {r['web']}"
      f" | 60 min antes: subía {f(r['chg60'] and r['chg60']*100)} %, 5 min {f(r['chg5'] and r['chg5']*100)} %, vol60 {f(r['vol60']/1000,1)}k USD | billeteras A {r['nA']} ({','.join(r['wallets'][:6])})")
p("")
def med(L, k):
    v = [r[k] for r in L if r.get(k) is not None]; return (st.median(v), len(v)) if v else (None, 0)
p("MEDIANAS ganadores vs perdedores (velas previas reales GT)")
for k, lab in (("mc", "MC entrada USD"), ("age_h", "edad del par h"), ("chg5", "subida 5 min antes"), ("chg15", "subida 15 min antes"), ("chg60", "subida 60 min antes"),
               ("desde_min60", "sobre el mínimo de la hora"), ("bajo_max60", "bajo el máximo de la hora"), ("vol5", "vol 5 min antes USD"), ("vol15", "vol 15 min antes USD"),
               ("vol60", "vol 60 min antes USD"), ("nA", "billeteras A"), ("temp", "temperatura pump.fun ayer"), ("soc", "redes sociales"), ("t_pico_min", "min hasta el pico (después)"), ("hold_min", "min en la operación (después)")):
    (a, na), (b, nb) = med(G, k), med(P, k)
    p(f"  {lab:32s} G {('-' if a is None else f'{a:.3g}'):>9} (n {na})   P {('-' if b is None else f'{b:.3g}'):>9} (n {nb})")
p("")
p("CORTES por la mediana de todos (prob. de ganar, suma USD sin tope, sin top3, mitades por fecha m1/m2)")
corte = sorted(r["ts"] for r in rows)[len(rows) // 2]
top3 = {r["tok"] for r in sorted(rows, key=lambda r: -r["usd"])[:3]}
def linea(lab, L):
    if not L: return
    s = sum(r["usd"] for r in L); s3 = sum(r["usd"] for r in L if r["tok"] not in top3)
    m1 = sum(r["usd"] for r in L if r["ts"] < corte); m2 = sum(r["usd"] for r in L if r["ts"] >= corte)
    p(f"  {lab:34s} n {len(L):3d} gana {sum(r['g'] for r in L)/len(L)*100:3.0f} % | USD {s:+7.1f} | sin top3 {s3:+7.1f} | m1 {m1:+7.1f} m2 {m2:+7.1f}")
for k in ("chg5", "chg15", "chg60", "desde_min60", "bajo_max60", "vol5", "vol15", "vol60", "mc", "age_h"):
    v = [r[k] for r in rows if r.get(k) is not None]
    if len(v) < 20: continue
    md = st.median(v)
    linea(f"{k} >= {md:.3g}", [r for r in rows if r.get(k) is not None and r[k] >= md])
    linea(f"{k} <  {md:.3g}", [r for r in rows if r.get(k) is not None and r[k] < md])
p("")
X2 = [r for r in rows if r["x2"]]
p(f"HICIERON x2 EN 24 h: {len(X2)} | de esos, trail30 ganó en {sum(r['g'] for r in X2)} y perdió en {sum(not r['g'] for r in X2)} (salió antes del impulso):")
for r in sorted([r for r in X2 if not r["g"]], key=lambda r: -r["mx24"]):
    p(f"  {r['sym'][:12]:12s} {r['tok']} pico x{r['mx24']:.1f} a los {r['t_pico_min'] and round(r['t_pico_min'])} min | trail30 salió a los {r['hold_min']:.0f} min con {r['usd']:+.1f} https://dexscreener.com/solana/{r['tok']}")
open("datos/estudios/integral/ganadores2_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
