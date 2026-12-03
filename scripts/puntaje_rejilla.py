"""Integral 3-dic (28), Fran 14:10 UTC: ¿hay una combinación mejor? Rejilla sobre el puntaje integral:
  momento de decisión K = 0, 5, 10, 20, 30 min | cuántos tomar (mejor 10/15/25/40/60 % por puntaje) | salida:
  TP x1,3 / x1,5 / x2 con piso -25/-35/-50 % ; venta de la MITAD en x1,5 y el resto con trail 35/50 % ; trail ancho 50 %.
Sin trampa: el puntaje de m1 se obtiene con validación cruzada DENTRO de m1 (5 partes, cada token puntuado por un modelo que no lo vio);
la combinación se elige con el resultado en m1 y se juzga UNA vez en m2 con el modelo entrenado en todo m1. Se informa cuántas se probaron."""
import runpy, io, contextlib, itertools, statistics as st
import numpy as np
from sklearn.model_selection import KFold
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_integral.py")
filas = g["filas"]; corte = g["corte"]; tope = g["tope"]
usd = lambda m: 20 * m * 0.94 - 20
def modelo(): return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, max_iter=2000))
def salida(v, ent, p_in, ex):
    tipo, a, b = ex; mx = p_in; mitad = None
    for j in range(ent + 1, len(v)):
        c = v[j][4]; mx = max(mx, c); nx = v[j + 1][1] if j + 1 < len(v) else c
        if tipo == "tp":
            if c >= a * p_in: return v[ent][0], v[j][0], c / p_in
            if c < (1 - b) * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in
        elif tipo == "mitad":            # vende la mitad en x1,5; el resto trail b desde el máximo; piso -a antes de x1,5
            if mitad is None:
                if c >= 1.5 * p_in: mitad = c / p_in
                elif c < (1 - a) * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in
            elif c < (1 - b) * mx: return v[ent][0], v[j][0], (mitad + min(c, nx) / p_in) / 2
        elif tipo == "trail":
            if c < (1 - a) * mx: return v[ent][0], v[j][0], min(c, nx) / p_in
    fin = v[-1][4] / p_in
    return v[ent][0], v[-1][0], ((mitad + fin) / 2 if mitad else fin)
EX = [("tp", a, b) for a in (1.3, 1.5, 2.0) for b in (0.25, 0.35, 0.5)] + [("mitad", a, b) for a in (0.35, 0.5) for b in (0.35, 0.5)] + [("trail", 0.5, 0)]
FR = (0.10, 0.15, 0.25, 0.40, 0.60)
out = []; p = out.append; RES = []
for K in (0, 5, 10, 20, 30):
    X, Y, INFO = filas(K); keys = list(X[0].keys())
    A = np.array([[np.nan if x[k] is None else float(x[k]) for k in keys] for x in X]); y = np.array(Y, dtype=int)
    m1 = np.array([i["e"]["ts"] < corte for i in INFO]); m2 = ~m1
    i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(i1):
        s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
    mod = modelo().fit(A[m1], y[m1]); s2 = mod.predict_proba(A[m2])[:, 1]
    I1 = [INFO[i] for i in i1]; I2 = [i for i, b in zip(INFO, m2) if b]
    for fr, ex in itertools.product(FR, EX):
        thr = np.quantile(s1, 1 - fr)
        L1 = [salida(i["v"], i["ent"], i["p_in"], ex) for i, s in zip(I1, s1) if s >= thr]
        L2 = [salida(i["v"], i["ent"], i["p_in"], ex) for i, s in zip(I2, s2) if s >= thr]
        if len(L1) < 15 or len(L2) < 15: continue
        u1 = sorted((usd(m) for *_, m in L1), reverse=True); u2 = sorted((usd(m) for *_, m in L2), reverse=True)
        RES.append(dict(K=K, fr=fr, ex=ex, n1=len(L1), n2=len(L2), u1=sum(u1), u2=sum(u2), s1=sum(u1[3:]), s2=sum(u2[3:]),
                        p1=sum(u1) / len(u1), p2=sum(u2) / len(u2), t1=tope([(a, b, usd(m)) for a, b, m in L1])[0], t2=tope([(a, b, usd(m)) for a, b, m in L2])[0],
                        g2=sum(u > 0 for u in u2) / len(u2) * 100))
def nom(r):
    t, a, b = r["ex"]
    ex = f"TP x{a} piso -{int(b*100)} %" if t == "tp" else (f"mitad en x1,5 + trail {int(b*100)} % (piso -{int(a*100)} %)" if t == "mitad" else "trail 50 %")
    return f"a los {r['K']:2d} min | mejor {int(r['fr']*100):2d} % | {ex}"
p(f"Combinaciones probadas: {len(RES)} (5 momentos x 5 tamaños x {len(EX)} salidas). Elegidas por m1 (validación cruzada), juzgadas en m2.")
p("\nMejores 12 por resultado en m1 (sin top3, para no premiar un solo token) -> cómo les fue en m2:")
p("Combinación | m1: n, USD, sin top3, tope100 | m2: n, USD, sin top3, tope100, gana %")
for r in sorted(RES, key=lambda r: -r["s1"])[:12]:
    p(f"  {nom(r):62s} | m1 n {r['n1']:3d} {r['u1']:+6.0f} sin3 {r['s1']:+6.0f} tope {r['t1']:+5.0f} | m2 n {r['n2']:3d} {r['u2']:+6.0f} sin3 {r['s2']:+6.0f} tope {r['t2']:+5.0f} gana {r['g2']:3.0f} %")
pos = [r for r in RES if r["s1"] > 0 and r["s2"] > 0]
p(f"\nPositivas sin top3 en m1 Y en m2: {len(pos)} de {len(RES)}")
for r in sorted(pos, key=lambda r: -(r["s1"] + r["s2"]))[:10]:
    p(f"  {nom(r):62s} | m1 {r['u1']:+6.0f} (sin3 {r['s1']:+5.0f}, tope {r['t1']:+5.0f}, n {r['n1']}) | m2 {r['u2']:+6.0f} (sin3 {r['s2']:+5.0f}, tope {r['t2']:+5.0f}, n {r['n2']})")
p(f"\nMejor resultado posible en m2 si eligiera mirando m2 (NO vale, solo para ver el techo): {max(r['s2'] for r in RES):+.0f} sin top3")
open("datos/estudios/integral/puntaje_rejilla_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
