"""Integral 3-dic (27), Fran 13:54 UTC: PUNTAJE INTEGRAL para elegir qué tokens tomar y cuándo, sin perder la mayoría de los ~492 que
multiplican. Junta TODO lo que se sabe en el momento de decidir:
  - perfil al verlo (MC, liq/MC, subida 1 h, cambio 5 min, vol 5 min/MC, compras/ventas 5 min, cadena),
  - escaneo al verlo (edad, holders, cambio de holders 1 h y 5 min, netos 1 h, orgánicos, traders, organic score, top holders),
  - hipótesis nuestras (h25/h27/h30/h31s/h33/h34/h34rt con señal antes de decidir) y temperatura de pump.fun,
  - comportamiento desde que lo vimos hasta el momento K (K = 0, 10, 30 min): subida, máximo, caída máx, volumen/MC, velas verdes, impulsos.
Modelo: árboles con poca profundidad (HistGradientBoosting) y regresión logística, entrenados SOLO con la mitad 1 (fechas viejas);
todo se juzga en la mitad 2. Objetivo: multiplica x1,5 desde el precio de entrada (cierre del minuto K+1).
Luego dinero en m2 con salida ancha (la que aguanta retrocesos de ~-48 % de los multiplicadores). Paper, solo estudio."""
import runpy, io, contextlib, csv, glob, os, collections, statistics as st, math
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/perfil_an.py")
T = [e for e in g["T"] if e["mc"] and (e["cob"] >= 20 or not e["viva"])]
corte = sorted(e["ts"] for e in T)[len(T) // 2]
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
U = collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"): U[r["token"]].append(r)
HIP = collections.defaultdict(list)
for f in glob.glob("datos/h*_sombra.tsv"):
    h = os.path.basename(f).replace("_sombra.tsv", "")
    if h not in ("h25", "h27", "h30", "h31s", "h33", "h34", "h34rt"): continue
    for r in csv.DictReader(open(f), delimiter="\t"):
        try: HIP[r["token"]].append(int(float(r["ts"])))
        except (ValueError, KeyError, TypeError): pass
usd = lambda m: 20 * m * 0.94 - 20
def filas(K):
    X = []; Y = []; INFO = []
    for e in T:
        v = [c for c in e["v"] if c[0] >= e["t0"]]
        if len(v) < K + 5 or not v[0][4]: continue
        ent = K + 1
        if ent >= len(v) or not v[ent][4]: continue
        p_in = v[ent][4]; post = v[ent:]
        y = max(c[4] for c in post) / p_in >= 1.5
        rows = [r for r in U.get(e["tok"], []) if int(r["ts"]) <= e["ts"] + 120]; r = rows[-1] if rows else {}
        w = v[:ent]; p0 = v[0][4]
        t_dec = v[ent][0]
        hs = [t for t in HIP.get(e["tok"], []) if t <= t_dec]
        x = dict(mc=e["mc"], liq_mc=e["liq_mc"], c1=e["c1"], c5=e["c5"], v5mc=e["v5mc"], bs5=e["bs5"],
                 sol=1 if e["cad"] == "solana" else 0, bsc=1 if e["cad"] == "bsc" else 0,
                 edad=num(r.get("edad_h")), holders=num(r.get("holders")), hchg1h=num(r.get("hold_chg1h")), hchg5m=num(r.get("hold_chg5m")),
                 netos1h=num(r.get("netos1h")), org1h=num(r.get("organicos1h")), traders1h=num(r.get("traders1h")), oscore=num(r.get("organic_score")),
                 top=num(r.get("top_holders")), temp=e["temp"], hip=len(hs), hip_reciente=1 if hs and t_dec - max(hs) < 6 * 3600 else 0,
                 ret_k=(w[-1][4] / p0 - 1) if K else 0, max_k=(max(c[2] for c in w) / p0 - 1) if K else 0, dd_k=(min(c[3] for c in w) / p0 - 1) if K else 0,
                 volmc_k=(sum(c[5] for c in w) / e["mc"]) if K else 0, verdes_k=(sum(c[4] > c[1] for c in w) / len(w)) if K else 0)
        X.append(x); Y.append(y); INFO.append(dict(e=e, v=v, ent=ent, p_in=p_in, mult0=max(c[4] for c in v[1:]) / v[1][4] >= 1.5 if v[1][4] else False))
    return X, Y, INFO
def salida(v, ent, p_in, modo):
    mx = p_in; arm = False
    for j in range(ent + 1, len(v)):
        c = v[j][4]; mx = max(mx, c)
        if modo == "ancha50": hit = c < 0.5 * mx
        elif modo == "ancha40": hit = c < 0.6 * mx
        elif modo.startswith("tp"):        # toma ganancia en x1,5 (cierre); piso -50 % o -35 % de la entrada
            if c >= 1.5 * p_in: return v[ent][0], v[j][0], c / p_in
            hit = c < (0.5 if modo == "tp15" else 0.65) * p_in
        elif modo == "armada":           # hasta x1,5 solo piso -50 % de la entrada; luego trail 35 %
            if mx >= 1.5 * p_in: arm = True
            hit = c < (0.65 * mx if arm else 0.5 * p_in)
        if hit:
            nx = v[j + 1][1] if j + 1 < len(v) else c
            return v[ent][0], v[j][0], min(c, nx) / p_in
    return v[ent][0], v[-1][0], v[-1][4] / p_in
def tope(L):
    caja = 100.0; ab = []; tom = []
    for t_in, t_out, u in sorted(L):
        for y in [y for y in ab if y[0] <= t_in]: caja += 20 + y[1]; ab.remove(y)
        if len(ab) >= 5 or caja < 20: continue
        caja -= 20; ab.append((t_out, u)); tom.append(u)
    return sum(tom), len(tom)
out = []; p = out.append
p("PUNTAJE INTEGRAL. Entrenado con m1 (fechas viejas), juzgado en m2. Objetivo: x1,5 desde la entrada. Series completas de la sombra.")
for K in (0, 10, 30):
    X, Y, INFO = filas(K)
    keys = list(X[0].keys())
    A = np.array([[np.nan if x[k] is None else float(x[k]) for k in keys] for x in X]); y = np.array(Y, dtype=int)
    m1 = np.array([i["e"]["ts"] < corte for i in INFO]); m2 = ~m1
    gb = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05, min_samples_leaf=20, random_state=0).fit(A[m1], y[m1])
    lr = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, max_iter=2000)).fit(A[m1], y[m1])
    p(f"\n##### Decisión a los {K} min de verlo | n {len(Y)} (m1 {m1.sum()}, m2 {m2.sum()}) | multiplican x1,5 desde ahí: m1 {y[m1].mean()*100:.0f} % m2 {y[m2].mean()*100:.0f} %")
    for nom, mod in (("árboles", gb), ("logística", lr)):
        s1 = mod.predict_proba(A[m1])[:, 1]; s2 = mod.predict_proba(A[m2])[:, 1]
        I2 = [i for i, b in zip(INFO, m2) if b]; y2 = y[m2]
        p(f"  Modelo {nom}: tomando el X % de mejor puntaje en m2 (corte del puntaje fijado con m1)")
        p("     toma % | n m2 | de los que multiplican, atrapa % | de lo tomado, multiplica % | " + " | ".join(f"USD salida {m} (sin top3 / tope100)" for m in ("ancha50", "armada", "tp15", "tp15_35")))
        for frac in (1.0, 0.6, 0.4, 0.25):
            thr = np.quantile(s1, 1 - frac) if frac < 1 else -1
            sel = s2 >= thr
            if sel.sum() < 10: continue
            rec = (sel & (y2 == 1)).sum() / max((y2 == 1).sum(), 1) * 100; prec = y2[sel].mean() * 100
            cel = []
            for modo in ("ancha50", "armada", "tp15", "tp15_35"):
                L = [salida(i["v"], i["ent"], i["p_in"], modo) for i, s in zip(I2, sel) if s]
                u = sorted((usd(m) for _, _, m in L), reverse=True)
                cel.append(f"{sum(u):+6.0f} ({sum(u[3:]):+6.0f} / {tope([(a, b, usd(m)) for a, b, m in L])[0]:+5.0f})")
            p(f"     {int(frac*100):4d} % | {sel.sum():4d} | {rec:5.0f} % | {prec:5.0f} % | " + " | ".join(cel))
    imp = sorted(zip(keys, lr[-1].coef_[0]), key=lambda x: -abs(x[1]))[:10]
    p("  Lo que más pesa (logística, + = más probable multiplicar): " + ", ".join(f"{k} {c:+.2f}" for k, c in imp))
open("datos/estudios/integral/puntaje_integral_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
