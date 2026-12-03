"""Frente W (Fran OK 3-dic 15:26 UTC, paper): congela el modelo de la regla W (puntaje_W.py, decisión a los 0 min, entrenado con la
mitad 1 de la sombra tras descarte liq/MC > 138 %) y el corte (mejor 10 % de la validación cruzada de m1 = 0,320) en un JSON que
frente_w.py usa en vivo sin sklearn. Se corre UNA vez; no se reentrena durante la prueba (hasta 20-dic)."""
import runpy, io, contextlib, json
import numpy as np
from sklearn.model_selection import KFold
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_rejilla.py")
filas, corte, modelo = g["filas"], g["corte"], g["modelo"]
def W(v, ent, p):
    for c in v[ent + 1:]:
        if c[4] >= 2 * p: return 1
        if c[4] < 0.65 * p: return 0
    return 0
X, Y, INFO = filas(0); keys = list(X[0].keys())
idx = [i for i, x in enumerate(X) if x["liq_mc"] is None or x["liq_mc"] <= 138]
A = np.array([[np.nan if X[i][k] is None else float(X[i][k]) for k in keys] for i in idx]); I = [INFO[i] for i in idx]
y = np.array([W(i["v"], i["ent"], i["p_in"]) for i in I]); m1 = np.array([i["e"]["ts"] < corte for i in I]); i1 = np.where(m1)[0]
s1 = np.zeros(len(i1))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1]); thr = float(np.quantile(s1, 0.9))
imp, sc, lr = mod[0], mod[1], mod[2]
M = dict(keys=keys, mediana=imp.statistics_.tolist(), media=sc.mean_.tolist(), escala=sc.scale_.tolist(), coef=lr.coef_[0].tolist(),
         intercepto=float(lr.intercept_[0]), corte=thr, creado="2026-12-03", nota="regla W congelada; no reentrenar hasta 20-dic")
# control: el JSON reproduce el puntaje de sklearn
z = ((np.where(np.isnan(A[~m1]), np.array(M["mediana"]), A[~m1]) - np.array(M["media"])) / np.array(M["escala"])) @ np.array(M["coef"]) + M["intercepto"]
assert np.allclose(1 / (1 + np.exp(-z)), mod.predict_proba(A[~m1])[:, 1]), "el JSON no reproduce el modelo"
json.dump(M, open("datos/frente_w_modelo.json", "w"), indent=1)
print("modelo congelado, corte", round(thr, 3), "variables", len(keys))
