"""Integral 3-dic (33): puntaje integral reentrenado para el evento que da dinero: W = cierra >= x2 ANTES de cerrar < -35 %
(antes el objetivo era x1,5 sin importar la caída). Población: descarte liq/MC > 138 % (quita casi todos los rugs y conserva 92 %
de los multiplicadores). Mismas variables que puntaje_integral.filas(K). Entrena m1 de la sombra (validación cruzada para el corte),
juzga m2 y los tokens nuevos comparables (fuera de muestra). Salida TP x2 / piso -35 % realista. Paper, solo estudio."""
import runpy, io, contextlib
import numpy as np
from sklearn.model_selection import KFold
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    gr = runpy.run_path("scripts/puntaje_rejilla.py"); gv = runpy.run_path("scripts/puntaje_validacion_2927.py")
filas, corte, modelo, tope = gr["filas"], gr["corte"], gr["modelo"], gr["tope"]
usd = lambda m: 20 * m * 0.94 - 20
def W(v, ent, p):
    for c in v[ent + 1:]:
        if c[4] >= 2 * p: return 1
        if c[4] < 0.65 * p: return 0
    return 0
def sal(v, ent, p):
    for j in range(ent + 1, len(v)):
        c = v[j][4]; nx = v[j + 1][1] if j + 1 < len(v) else c
        if c >= 2 * p or c < 0.65 * p: return v[ent][0], v[j][0], min(c, nx) / p
    return v[ent][0], v[-1][0], v[-1][4] / p
ok = lambda lm: lm is None or lm <= 138
out = []; pr = out.append
for K in (0, 5):
    X, Y, INFO = filas(K); keys = list(X[0].keys())
    idx = [i for i, x in enumerate(X) if ok(x["liq_mc"])]
    A = np.array([[np.nan if X[i][k] is None else float(X[i][k]) for k in keys] for i in idx])
    y = np.array([W(INFO[i]["v"], INFO[i]["ent"], INFO[i]["p_in"]) for i in idx]); I = [INFO[i] for i in idx]
    m1 = np.array([i["e"]["ts"] < corte for i in I]); i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
    mod = modelo().fit(A[m1], y[m1]); s2 = mod.predict_proba(A[~m1])[:, 1]
    # nuevos comparables (solo K=5 tiene variables construidas igual)
    N = [gv["mc_ok"][i] for i in gv["comp"] if ok(gv["mc_ok"][i]["x"]["liq_mc"])]
    if K == 0:   # a los 0 min: variables de comportamiento en 0 y entrada en el cierre del minuto 1, igual que filas(0)
        N = [dict(n, x=dict(n["x"], ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0), ent=1, p_in=n["v"][1][4]) for n in N if n["v"][1][4]]
    if N:
        sn = mod.predict_proba(np.array([[np.nan if n["x"][k] is None else float(n["x"][k]) for k in keys] for n in N]))[:, 1]
        yn = np.array([W(n["v"], n["ent"], n["p_in"]) for n in N])
    pr(f"\n## Decisión a los {K} min | tras descarte n {len(idx)} | W base m1 {y[m1].mean()*100:.0f} % m2 {y[~m1].mean()*100:.0f} %" + (f" nuevos comp {yn.mean()*100:.0f} % (n {len(N)})" if N else ""))
    pr("  mejor % (corte de m1) | grupo: n, W %, atrapa de los W, USD, sin top3, tope100")
    for fr in (0.10, 0.20, 0.33, 0.50):
        thr = np.quantile(s1, 1 - fr); cel = []
        grupos = [("m1 (VC)", [I[i] for i in i1], s1, y[m1]), ("m2", [i for i, b in zip(I, m1) if not b], s2, y[~m1])]
        if N: grupos.append(("nuevos", [dict(v=n["v"], ent=n["ent"], p_in=n["p_in"], e=dict(cad=n["cad"])) for n in N], sn, yn))
        for nom, II, S, yy in grupos:
            sel = S >= thr
            if sel.sum() == 0: cel.append(f"{nom} 0"); continue
            L = [sal(i["v"], i["ent"], i["p_in"]) for i, s in zip(II, sel) if s]; u = sorted((usd(z[2]) for z in L), reverse=True)
            cel.append(f"{nom} n{sel.sum()} W{yy[sel].mean()*100:.0f}% atrapa {yy[sel].sum()}/{yy.sum()} {sum(u):+.0f} s3 {sum(u[3:]):+.0f} tope {tope([(a, b, usd(m)) for a, b, m in L])[0]:+.0f}")
        pr(f"  {int(fr*100):2d} % (>= {thr:.3f}) | " + " | ".join(cel))
    pr("  Pesos (logística): " + ", ".join(f"{k} {c:+.2f}" for k, c in sorted(zip(keys, mod[-1].coef_[0]), key=lambda t: -abs(t[1]))[:8]))
open("datos/estudios/integral/puntaje_W_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
# Auditoría K=0, mejor 10 %: cadenas y entradas fuera de muestra
import collections
X, Y, INFO = filas(0); keys = list(X[0].keys())
idx = [i for i, x in enumerate(X) if ok(x["liq_mc"])]
A = np.array([[np.nan if X[i][k] is None else float(X[i][k]) for k in keys] for i in idx]); I = [INFO[i] for i in idx]
y = np.array([W(i["v"], i["ent"], i["p_in"]) for i in I]); m1 = np.array([i["e"]["ts"] < corte for i in I]); i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1]); thr = np.quantile(s1, 0.9); s2 = mod.predict_proba(A[~m1])[:, 1]
aud = []; q = aud.append
for nom, II, S in (("m1", [I[i] for i in i1], s1), ("m2", [i for i, b in zip(I, m1) if not b], s2)):
    for cad in ("solana", "bsc", "robinhood"):
        L = [sal(i["v"], i["ent"], i["p_in"]) for i, s in zip(II, S) if s >= thr and i["e"]["cad"] == cad]
        q(f"{nom} {cad}: n {len(L)} USD {sum(usd(z[2]) for z in L):+.0f}")
N = [gv["mc_ok"][i] for i in gv["comp"] if ok(gv["mc_ok"][i]["x"]["liq_mc"])]
N = [dict(n, x=dict(n["x"], ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0), ent=1, p_in=n["v"][1][4]) for n in N if n["v"][1][4]]
sn = mod.predict_proba(np.array([[np.nan if n["x"][k] is None else float(n["x"][k]) for k in keys] for n in N]))[:, 1]
import datetime as dt
for n, s in sorted(zip(N, sn), key=lambda t: t[0]["ts"]):
    if s < thr: continue
    z = sal(n["v"], n["ent"], n["p_in"])
    q(f"nuevo {dt.datetime.fromtimestamp(n['ts'], dt.UTC):%d-%b %H:%M} | {n['sym']} | {n['cad']} | {n['tok']} | MC {n['x']['mc']/1e3:.0f}k | puntaje {s:.2f} | x{z[2]:.2f} {usd(z[2]):+.1f}")
open("datos/estudios/integral/puntaje_W_3dic.txt", "a").write("\nAuditoría a los 0 min, mejor 10 %:\n" + "\n".join(aud) + "\n")
print("\n".join(aud))
