"""Integral 3-dic: ¿qué tenían distinto los ganadores de los perdedores? Consensos en vivo, precio GT (velas 1 min).
Ganador = trail30 a precio GT con 6 % de costos > 0. Solo variables conocidas AL MOMENTO de entrar (sin mirar el futuro),
salvo las marcadas 'después'. Paper, estudio, no regla."""
import json, csv, glob, sys, statistics as st, collections, datetime as dt, re
sys.argv = ["x", "datos/estudios/integral/consensos_gt.json"]
src = open("scripts/integral_sim.py").read().split("out = []")[0]
exec(src)
INFO = json.load(open("datos/estudios/integral/dex_info.json"))
# temperatura pump.fun ayer
pf = {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in json.load(open("datos/estudios/temperatura/pumpfun_vol.json"))["totalDataChart"]}
def temp(d):
    y = d - dt.timedelta(days=1); prev = [pf[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in pf]
    return pf[y] / st.median(prev) if y in pf and len(prev) > 20 else None
# escucha: trades por pool antes de la entrada
pools = {}
for tok, ts, sym, t30, mx, pool, pr in json.load(open("datos/estudios/integral/consensos_gt.json")): pools.setdefault(pool, ts)
act = collections.defaultdict(lambda: {"pre_n": 0, "pre_sol": 0.0, "pre_buy": set(), "pre_sell": 0, "a_n": set(), "post_n": 0, "post_buy": set()})
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        ts0 = pools.get(r["clave"])
        if ts0 is None: continue
        try: t = float(r["recv_ts"]); s = float(r["sol"] or 0)
        except ValueError: continue
        a = act[r["clave"]]
        if r["tipo"] == "trade" and ts0 - 120 <= t < ts0:
            a["pre_n"] += 1; a["pre_sol"] += s
            if r["operador"] in ("c", "compra", "1", "True", "b"): a["pre_buy"].add(r["billetera"])
        if r["tipo"] == "trade" and ts0 <= t < ts0 + 120:
            a["post_n"] += 1
        if r["tipo"] in ("A_compra", "C_consenso") and ts0 - 3600 <= t <= ts0 + 5: a["a_n"].add(r["billetera"])
rows = []
for e in E:
    t0, p0 = entrada(e, 0)
    ts1, m, est = salir(e, t0, p0, "trail30")
    usd = 20 * m * 0.94 - 20
    pre = [c for c in e["vel"] if c[0] < e["ts"]]
    allv = V[f"{e['tok']}|{e['ts']}"]["m1"]
    prev = [c for c in allv if e["ts"] - 3600 <= c[0] < e["ts"]]
    def chg(mins):
        c = [x for x in allv if x[0] <= e["ts"] - mins * 60]
        return (p0 / c[-1][4] - 1) if c else None
    info = INFO.get(e["tok"], {})
    sup = info.get("sup"); mc = p0 * sup if sup else None
    age = (e["ts"] - info["created"] / 1000) / 3600 if info.get("created") else None
    pool = [x for x in json.load(open("datos/estudios/integral/consensos_gt.json")) if x[0] == e["tok"]][0][5]
    a = act.get(pool, {})
    vol60 = sum(c[5] for c in prev) if prev else 0
    mx24 = max([c[2] for c in e["vel"] if t0 <= c[0] <= t0 + 86400] or [p0]) / p0
    rows.append(dict(sym=e["sym"], tok=e["tok"], ts=e["ts"], usd=usd, g=usd > 0, x2=mx24 >= 2, mx24=mx24,
                     mc=mc, age_h=age, chg5=chg(5), chg15=chg(15), chg60=chg(60), vol60=vol60,
                     pre_n=a.get("pre_n"), pre_sol=a.get("pre_sol"), nA=len(a.get("a_n", ())), post_n=a.get("post_n"),
                     temp=temp(dt.datetime.fromtimestamp(e["ts"], dt.UTC).date()), dex=info.get("dex"), soc=info.get("soc"), web=info.get("web"),
                     hora=dt.datetime.fromtimestamp(e["ts"], dt.UTC).hour))
json.dump(rows, open("datos/estudios/integral/ganadores_filas.json", "w"), default=str)
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
G = [r for r in rows if r["g"]]; P = [r for r in rows if not r["g"]]
corte = sorted(r["ts"] for r in rows)[len(rows)//2]
p(f"Consensos con velas: {len(rows)} | ganadores (trail30 GT > 0) {len(G)} | perdedores {len(P)} | x2 en 24 h desde la entrada: {sum(r['x2'] for r in rows)}")
def med(v):
    v = [x for x in v if x is not None]; return (f"{st.median(v):.3g}", len(v)) if v else ("-", 0)
p("\nMedianas, ganadores vs perdedores (n con dato):")
for k, lab in (("mc", "MC al entrar (USD)"), ("age_h", "edad del par (h)"), ("chg5", "subida 5 min antes"), ("chg15", "subida 15 min antes"),
               ("chg60", "subida 60 min antes"), ("vol60", "volumen GT 60 min antes (USD)"), ("pre_n", "trades 2 min antes (escucha)"),
               ("pre_sol", "SOL 2 min antes (escucha)"), ("nA", "billeteras A dentro"), ("temp", "temperatura pump.fun ayer"),
               ("soc", "redes sociales (hoy)"), ("post_n", "trades 2 min DESPUÉS (no usable al entrar)")):
    g, ng = med([r[k] for r in G]); q, nq = med([r[k] for r in P])
    p(f"  {lab:42s} G {g:>9s} (n {ng:3d}) | P {q:>9s} (n {nq:3d})")
def res(s):
    if not s: return "-"
    u = sorted(r["usd"] for r in s)
    return (f"n {len(s):3d} gana {sum(r['g'] for r in s):2d} ({sum(r['g'] for r in s)/len(s):3.0%}) USD {sum(u):+7.1f} sin top3 {sum(u[:-3]) if len(u)>3 else 0:+6.1f}"
            f" | m1 {sum(r['usd'] for r in s if r['ts']<corte):+6.1f} m2 {sum(r['usd'] for r in s if r['ts']>=corte):+6.1f}")
p("\nCortes por mediana de cada variable (al entrar). Base: " + res(rows))
for k in ("mc", "age_h", "chg5", "chg15", "chg60", "vol60", "pre_n", "pre_sol", "nA", "temp", "soc"):
    v = sorted(r[k] for r in rows if r[k] is not None)
    if len(v) < 20: continue
    m = v[len(v)//2]
    p(f"  {k:8s} < {m:.3g}: {res([r for r in rows if r[k] is not None and r[k] < m])}")
    p(f"  {k:8s} >= {m:.3g}: {res([r for r in rows if r[k] is not None and r[k] >= m])}")
p("\nDex:"); [p(f"  {d}: {res([r for r in rows if r['dex']==d])}") for d in sorted({r['dex'] for r in rows}, key=str)]
p("\nGanadores (a precio GT):")
for r in sorted(G, key=lambda r: -r["usd"]):
    p(f"  {r['sym'][:12]:12s} {r['tok']} USD {r['usd']:+6.1f} máx24h x{r['mx24']:.1f} MC {str(r["mc"] and round(r["mc"])):>9} edad {r['age_h'] and round(r['age_h'],1)} h  5m antes {r['chg5'] and round(r['chg5']*100)} %  https://dexscreener.com/solana/{r['tok']}")
p("\nAviso: n chico (135), muchas variables probadas -> riesgo de azar; mitades por fecha.")
txt = "\n".join(out); print(txt); open("datos/estudios/integral/ganadores_3dic.txt", "w").write(txt + "\n")
