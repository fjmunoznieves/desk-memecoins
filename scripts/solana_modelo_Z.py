"""Modelo integral Solana sobre mig180 (Z = migraciones al azar 180 días, sin sesgo). Fran 6-dic 23:35 UTC: "no hay otra regla de trabajo
integral ... con todo el historial". Junta TODAS las variables disponibles en el cruce (solo pasado): velas (edad desde migración, vol 1 h y
6 h / MC, subida 1 h, velas verdes 30 min, vol de la vela del cruce / media 60 min, velocidad desde la mitad del nivel, retroceso, hora UTC),
billeteras A (primera compra de cada A en el año: vector_profundo + vector_ops_A_289 + consenso_A_compras) antes del cruce y en 6 h, nivel.
Objetivo: x2 antes de -50 %. Entrena en el 60 % más viejo (por fecha), prueba en el 40 % más nuevo. Elige el corte de probabilidad SOLO
en entrenamiento. Reporta en prueba: n, acierto vs equilibrio (~39 %), USD con TP x2 / piso -50 % (20 USD, 6 %), sin top3, cartera 100.
Salida: datos/estudios/integral/solana_modelo_Z.txt"""
import os, csv
os.environ["UNIV"] = "Z"; os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # ').replace('p2("Velocidad', 'pass  # '))
import time
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
A = collections.defaultdict(list)
for fa, col in (("datos/vector_profundo.tsv", "primera_compra"), ("datos/vector_ops_A_289.tsv", "primera_compra"), ("datos/consenso_A_compras.tsv", "ts")):
    for r in csv.DictReader(open(fa), delimiter="\t"):
        try: A[r["token"]].append((float(r[col]), r["billetera"]))
        except Exception: pass
EN = "TP x2 / piso -50 %"
X, Y, R, T, I = [], [], [], [], []
for i, x in enumerate(S):
    if x["L"] > 0.5: continue
    s, k = x["s"], x["k"]; ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]; t = ts[k]
    w60 = (ts > t - 3600) & (ts <= t); w6 = (ts > t - 21600) & (ts <= t); w30 = (ts > t - 1800) & (ts <= t)
    m60 = vo[w60].mean() if w60.any() else 0
    f = [x["L"], (t - s["t0"]) / 3600, vo[w60].sum() / (mc[k] * 1e6), vo[w6].sum() / (mc[k] * 1e6),
         c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1, float((c[w30] > o[w30]).mean()) if w30.any() else 0,
         vo[k] / m60 if m60 else 0, x["vel"], x["retro"], time.gmtime(t).tm_hour,
         len({b for tt, b in A.get(s["tok"], []) if tt <= t}), len({b for tt, b in A.get(s["tok"], []) if t - 21600 <= tt <= t})]
    r = res(i, EN); X.append(f); R.append(r); Y.append(1 if r[0] > 0 else 0); T.append(t); I.append(i)
NOM = ["nivel", "edad_h", "vol1h/MC", "vol6h/MC", "sube1h", "verdes30", "volcruce/media60", "vel", "retro", "hora", "A_antes", "A_6h"]
X = np.nan_to_num(np.array(X, dtype=float), posinf=1e6); Y = np.array(Y); orden = np.argsort(T); n = len(orden); cut = int(n * 0.6)
tr, te = orden[:cut], orden[cut:]
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def linea(idx, et):
    if len(idx) == 0: return p(f"   {et}: n 0")
    rr = [R[j] for j in idx]; v = sorted(20 * r[0] for r in rr)
    by = collections.defaultdict(float)
    for j in idx: by[S[I[j]]["s"]["tok"]] += 20 * R[j][0]
    s3_ = sum(sorted(by.values())[:-3])
    p(f"   {et}: n {len(idx)} | acierto {Y[idx].mean()*100:.0f} % | {sum(v):+.0f} USD | sin top3 {s3_:+.0f} | cartera 100 {cartera(rr):+.0f}")
p(f"MODELO INTEGRAL SOLANA en mig180 (sin sesgo) | cruces 0,1-0,5M: {n} | entrena {len(tr)} (hasta {time.strftime('%Y-%m-%d', time.gmtime(T[tr[-1]]))}) | prueba {len(te)}")
p(f"Objetivo x2 antes de -50 % | equilibrio ~39 % | base entrena {Y[tr].mean()*100:.0f} % prueba {Y[te].mean()*100:.0f} % | con A antes del cruce: {int((X[:,10]>0).sum())}")
linea(te, "BASE sin filtro (prueba, todos los cruces)")
for nom, mod in (("logística", LogisticRegression(max_iter=2000, C=0.5)), ("árboles (gradient boosting)", HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05))):
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
    Xt = (X - mu) / sd if nom == "logística" else X
    mod.fit(Xt[tr], Y[tr]); ptr = mod.predict_proba(Xt[tr])[:, 1]; pte = mod.predict_proba(Xt[te])[:, 1]
    p(f"\n{nom}:")
    for q in (0.5, 0.7, 0.8, 0.9):
        c_ = np.quantile(ptr, q)
        p(f"  corte = percentil {q*100:.0f} del entrenamiento (prob >= {c_:.2f}); acierto en entrenamiento {Y[tr][ptr>=c_].mean()*100:.0f} %")
        linea(te[pte >= c_], "PRUEBA")
    if nom == "logística": p("  coeficientes: " + ", ".join(f"{a} {b:+.2f}" for a, b in sorted(zip(NOM, mod.coef_[0]), key=lambda z: -abs(z[1]))))
open("datos/estudios/integral/solana_modelo_Z.txt", "w").write("\n".join(O) + "\n")
