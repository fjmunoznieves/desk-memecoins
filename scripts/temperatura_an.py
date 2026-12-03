"""Temperatura del mercado (3-dic, Fran OK). Estudio, no regla. Paper.
Temperatura del día d-1 = serie / mediana de sus 30 días previos (ratio; >1 = más caliente que lo normal).
Resultado: % de tokens creados en d (universo creadores, pump con pool) que llegan a 500k / 1M.
Terciles de temperatura (cortes por los propios datos), mitades por fecha."""
import csv, glob, json, statistics as st, datetime as dt, collections
D = "datos/estudios/temperatura/"
def serie(f):
    d = json.load(open(D + f + ".json"))
    return {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in d["totalDataChart"]}
S = {"dex_solana": serie("dex_solana"), "pumpfun_vol": serie("pumpfun_vol"), "pumpswap_vol": serie("pumpswap_vol"), "pumpfun_fees": serie("pumpfun_fees")}
st_ = json.load(open(D + "stable_solana.json"))
stab = {dt.datetime.fromtimestamp(int(x["date"]), dt.UTC).date(): x["totalCirculatingUSD"]["peggedUSD"] for x in st_}
S["stable_flujo7d"] = {d: stab[d] - stab[d - dt.timedelta(days=7)] for d in stab if d - dt.timedelta(days=7) in stab}
pr = json.load(open(D + "sol_precio.json"))["coins"]["coingecko:solana"]["prices"]
sol = {dt.datetime.fromtimestamp(p["timestamp"], dt.UTC).date(): p["price"] for p in pr}
S["sol_7d"] = {d: sol[d] / sol[d - dt.timedelta(days=7)] - 1 for d in sol if d - dt.timedelta(days=7) in sol}
def temp(name, d):
    s = S[name]; y = d - dt.timedelta(days=1)
    if y not in s: return None
    if name in ("stable_flujo7d", "sol_7d"): return s[y]
    prev = [s[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in s]
    if len(prev) < 20 or st.median(prev) <= 0: return None
    return s[y] / st.median(prev)
# universo
P = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t") if r.get("creado")}
A = {}
for f in glob.glob("datos/estudios/creadores/ath_*.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"): A[r["token"]] = r
T = []
for t, r in P.items():
    if t not in A or not A[t].get("mc_max") or not t.endswith("pump"): continue
    d = dt.datetime.fromtimestamp(int(r["creado"]) // 1000, dt.UTC).date()
    if d < dt.date(2025, 3, 1) or d > dt.date(2026, 11, 28): continue
    mx = float(A[t]["mc_max"]); T.append(dict(d=d, g=mx >= 5e5, g1=mx >= 1e6))
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
p(f"Universo: {len(T)} tokens pump con pool (que tocaron nuestras billeteras), 1-mar-2025 a 28-nov-2026. Base >=500k {sum(x['g'] for x in T)/len(T):.1%}")
por = collections.defaultdict(list)
for x in T: por[x["d"]].append(x)
dias = sorted(por); corte = dias[len(dias)//2]
p(f"Días {len(dias)}; mitad 1 hasta {corte}")
f = lambda s, k="g": f"{sum(y[k] for y in s)/len(s):5.1%} (n {len(s)})" if s else "-"
for name in S:
    V = [(temp(name, d), d) for d in dias]; V = [(v, d) for v, d in V if v is not None]
    if len(V) < 60: p(f"\n{name}: pocos días ({len(V)})"); continue
    vs = sorted(v for v, _ in V); c1, c2 = vs[len(vs)//3], vs[2*len(vs)//3]
    p(f"\n{name} (temperatura de ayer; cortes {c1:.2f} / {c2:.2f}; {len(V)} días)")
    for lab, cond in (("frío", lambda v: v < c1), ("medio", lambda v: c1 <= v < c2), ("caliente", lambda v: v >= c2)):
        s = [x for v, d in V if cond(v) for x in por[d]]
        m1 = [x for v, d in V if cond(v) and d < corte for x in por[d]]; m2 = [x for v, d in V if cond(v) and d >= corte for x in por[d]]
        p(f"  {lab:8s} >=500k {f(s)}  >=1M {f(s,'g1')} | m1 {f(m1)} | m2 {f(m2)}")
p("\nAviso: universo sesgado (tokens que tocaron nuestras billeteras); 'llega a 500k' en toda su vida, no plata; cortes por terciles de los propios datos.")
txt = "\n".join(out); print(txt); open(D + "resultado_3dic.txt", "w").write(txt + "\n")
