"""Integral 3-dic (5): tokens que el escaneo vio y NO entramos (estudio_reglas_sombra, 'medido'). x2 = máximo 24 h >= +100 % desde la detección.
Qué tenían distinto al momento de verlos. Un token = su primera detección medida. Paper, estudio, no regla."""
import csv, statistics as st, collections, datetime as dt
R = [r for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t") if r["estado"] == "medido" and r["max24_pct"]]
R.sort(key=lambda r: int(r["ts"])); first = {}
for r in R: first.setdefault(r["direccion"], r)
T = list(first.values())
num = lambda v: float(v) if v not in ("", None) else None
for r in T:
    r["mx"] = float(r["max24_pct"]); r["x2"] = r["mx"] >= 100; r["hora_bog"] = (dt.datetime.fromtimestamp(int(r["ts"]), dt.UTC).hour - 5) % 24
    r["sim"] = num(r["sim_pct"]); r["fin"] = num(r["fin24_pct"])
    for k in ("mc", "liq", "v5", "bs5", "c5", "c1", "holders"): r[k] = num(r[k])
    r["liq_mc"] = r["liq"] / r["mc"] * 100 if r["liq"] and r["mc"] else None
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
X = [r for r in T if r["x2"]]; N = [r for r in T if not r["x2"]]
p(f"Tokens vistos y no comprados, medidos: {len(T)} (primera detección) | x2 en 24 h: {len(X)} ({len(X)/len(T)*100:.0f} %) | {T[0]['hora_utc']} a {T[-1]['hora_utc']}")
for m in (2, 3, 4, 5, 10, 20): p(f"  x{m}+: {sum(1 for r in T if r['mx'] >= (m-1)*100)}")
p("  fin a 24 h de los x2 (mediana): %+.0f %%  | simulación sombra de los x2 (mediana): %+.0f %%" % (st.median([r["fin"] for r in X if r["fin"] is not None]), st.median([r["sim"] for r in X if r["sim"] is not None])))
p("")
p("MEDIANAS al momento de verlos: x2 vs resto")
for k, lab in (("mc", "MC USD"), ("liq", "liquidez USD"), ("liq_mc", "liquidez/MC %"), ("v5", "volumen 5 min USD"), ("bs5", "compras/ventas 5 min"), ("c5", "cambio 5 min %"), ("c1", "cambio 1 h %"), ("holders", "holders")):
    a = [r[k] for r in X if r[k] is not None]; b = [r[k] for r in N if r[k] is not None]
    if a and b: p(f"  {lab:24s} x2 {st.median(a):>10.3g} (n {len(a)})   resto {st.median(b):>10.3g} (n {len(b)})")
p("")
corte = int(T[len(T)//2]["ts"])
def linea(lab, L):
    if len(L) < 15: return
    x = sum(r["x2"] for r in L); s = [r["sim"] for r in L if r["sim"] is not None]
    m1 = [r for r in L if int(r["ts"]) < corte]; m2 = [r for r in L if int(r["ts"]) >= corte]
    pc = lambda Z: f"{sum(r['x2'] for r in Z)/len(Z)*100:3.0f} %" if Z else "  -"
    p(f"  {lab:30s} n {len(L):4d} | x2 {x/len(L)*100:3.0f} % (m1 {pc(m1)}, m2 {pc(m2)}) | sim sombra media {st.mean(s) if s else 0:+6.1f} %")
p("POR GRUPO (x2 % = probabilidad de hacer x2 en 24 h; mitades por fecha)")
for lab, fn in (("cadena", lambda r: r["cadena"]), ("banda", lambda r: r["banda"]), ("filtros", lambda r: r["fallos"] or "ninguno")):
    p(f" {lab}:")
    g = collections.defaultdict(list)
    for r in T: g[fn(r)].append(r)
    for k, L in sorted(g.items(), key=lambda kv: -len(kv[1]))[:12]: linea(str(k), L)
p(" hora Bogotá:")
for a, b in ((0, 6), (6, 12), (12, 18), (18, 24)): linea(f"{a}-{b} h", [r for r in T if a <= r["hora_bog"] < b])
p(" cortes por mediana:")
for k in ("mc", "liq", "liq_mc", "v5", "bs5", "c5", "c1", "holders"):
    v = [r[k] for r in T if r[k] is not None]
    if len(v) < 30: continue
    md = st.median(v)
    linea(f"{k} >= {md:.3g}", [r for r in T if r[k] is not None and r[k] >= md]); linea(f"{k} <  {md:.3g}", [r for r in T if r[k] is not None and r[k] < md])
p(" MC al verlos:")
for a, b in ((0, 50e3), (50e3, 100e3), (100e3, 150e3), (150e3, 250e3), (250e3, 500e3), (500e3, 1e6), (1e6, 1e12)):
    linea(f"{a/1e3:.0f}-{b/1e3:.0f}k", [r for r in T if r["mc"] is not None and a <= r["mc"] < b])
p("")
p("LOS 30 x10+ (contrato, cadena, MC al verlos, filtros que los frenaron, máximo 24 h)")
for r in sorted([r for r in T if r["mx"] >= 900], key=lambda r: -r["mx"]):
    ch = {"solana": "solana", "bsc": "bsc", "robinhood": "robinhood"}.get(r["cadena"], r["cadena"])
    p(f"- {r['simbolo']} | {r['direccion']} | {ch} | {r['hora_utc']} UTC | MC {r['mc'] and round(r['mc']/1e3)}k | banda {r['banda']} | filtros {r['fallos'] or 'ninguno'} | x{1 + r['mx']/100:.1f} | https://dexscreener.com/{ch}/{r['direccion']}")
open("datos/estudios/integral/noentramos_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
