"""Estudio Solana (Fran 4-dic 17:14 UTC: "la regla queda como está, pero prueba alternativas con lo que detectes que funciona en Solana").
Paper, solo estudio: no cambia la regla en vivo. Datos: los mismos del modelo W (sombra 15-nov→3-dic con velas GT 1 min, decisión a los 0 min,
descarte liq/MC > 138 %) + tokens nuevos comparables (puntaje_validacion_2927). Solo Solana.
1) Variable por variable: quintiles, % W y USD con salida realista (TP x2 / piso -35 %, 20 USD, costos 6 %) en cada mitad (m1 / m2 por fecha).
   Una pista vale solo si el mismo quintil es positivo en las DOS mitades.
2) Modelo solo-Solana (misma logística) entrenado en m1, juzgado en m2 (fuera de muestra), corte = mejor 10 % de m1.
Todo umbral sale del histórico (quintiles); nada a criterio."""
import runpy, io, contextlib
import numpy as np
from sklearn.model_selection import KFold
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_W.py")
filas, corte, modelo, W, sal, ok, usd, gv = g["filas"], g["corte"], g["modelo"], g["W"], g["sal"], g["ok"], g["usd"], g["gv"]
X, Y, INFO = filas(0); keys = list(X[0].keys())
R = []
for x, i in zip(X, INFO):
    if i["e"]["cad"] != "solana" or not ok(x["liq_mc"]): continue
    R.append(dict(x=x, ts=i["e"]["ts"], tok=i["e"]["tok"], v=i["v"], ent=i["ent"], p=i["p_in"], fuente="sombra"))
for n in gv["mc_ok"]:
    if n["cad"] != "solana" or not ok(n["x"]["liq_mc"]) or not n["v"][1][4]: continue
    x = {k: (0.0 if k in ("ret_k", "max_k", "dd_k", "volmc_k", "verdes_k") else n["x"].get(k)) for k in keys}
    R.append(dict(x=x, ts=n["ts"], tok=n["tok"], v=n["v"], ent=1, p=n["v"][1][4], fuente="nuevos"))
for r in R: r["w"] = W(r["v"], r["ent"], r["p"]); r["u"] = usd(sal(r["v"], r["ent"], r["p"])[2]); r["m1"] = r["ts"] < corte
out = []; o = out.append
n1 = sum(r["m1"] for r in R); n2 = len(R) - n1
o(f"SOLANA (paper, estudio) | casos {len(R)} (m1 {n1}, m2 {n2}) | W {sum(r['w'] for r in R)} ({sum(r['w'] for r in R)/len(R)*100:.0f} %) | "
  f"entrar a todos: m1 {sum(r['u'] for r in R if r['m1']):+.0f} USD, m2 {sum(r['u'] for r in R if not r['m1']):+.0f} USD (BASE sin filtro)")
o("\n1) Quintiles por variable (cortes de m1). Se marca ** si el quintil es positivo en m1 Y m2:")
pistas = []
for k in keys:
    v1 = np.array([r["x"][k] for r in R if r["m1"] and r["x"][k] is not None], float)
    if len(v1) < 50 or len(set(v1)) < 5: continue
    q = np.quantile(v1, [.2, .4, .6, .8])
    lin = []
    for b in range(5):
        lo = -np.inf if b == 0 else q[b - 1]; hi = np.inf if b == 4 else q[b]
        S = [r for r in R if r["x"][k] is not None and lo <= r["x"][k] < hi]
        a = [r for r in S if r["m1"]]; c = [r for r in S if not r["m1"]]
        if not a or not c: continue
        u1, u2 = sum(r["u"] for r in a), sum(r["u"] for r in c)
        mark = "**" if u1 > 0 and u2 > 0 else "  "
        lin.append(f"{mark}Q{b+1} [{lo:.3g},{hi:.3g}) m1 n{len(a)} W{sum(r['w'] for r in a)/len(a)*100:.0f}% {u1:+.0f} | m2 n{len(c)} W{sum(r['w'] for r in c)/len(c)*100:.0f}% {u2:+.0f}")
        if mark == "**": pistas.append((k, b + 1, lo, hi, len(a), u1, len(c), u2))
    o(f"  {k}:"); [o("     " + l) for l in lin]
o("\nPISTAS (positivas en las dos mitades): " + (str(len(pistas)) if pistas else "ninguna"))
for k, b, lo, hi, na, u1, nc, u2 in pistas: o(f"  {k} Q{b} [{lo:.3g},{hi:.3g}): m1 n{na} {u1:+.0f} USD | m2 n{nc} {u2:+.0f} USD")
# 2) modelo solo Solana
A = np.array([[np.nan if r["x"][k] is None else float(r["x"][k]) for k in keys] for r in R]); y = np.array([r["w"] for r in R])
m1 = np.array([r["m1"] for r in R]); i1 = np.where(m1)[0]; s = np.zeros(len(R))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s[i1[te]] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1]); s[~m1] = mod.predict_proba(A[~m1])[:, 1]; thr = np.quantile(s[m1], 0.9)
o(f"\n2) Modelo solo-Solana (corte mejor 10 % de m1 = {thr:.3f}):")
for lab, msk in (("m1 (validación cruzada)", m1), ("m2 (fuera de muestra)", ~m1)):
    S = [r for r, sc, b in zip(R, s, msk) if b and sc >= thr]
    if S:
        u = sorted((r["u"] for r in S), reverse=True)
        o(f"  {lab}: n {len(S)} | W {sum(r['w'] for r in S)/len(S)*100:.0f} % | {sum(u):+.1f} USD | sin top3 {sum(u[3:]):+.1f}")
o("  Pesos: " + ", ".join(f"{k} {c:+.2f}" for k, c in sorted(zip(keys, mod[-1].coef_[0]), key=lambda t: -abs(t[1]))[:8]))
open("datos/estudios/integral/solana_W_4dic.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
# 3) ¿la salida es la que no sirve en Solana? Rejilla TP / piso (llenado realista) sobre la BASE sin filtro y sobre el mejor 10 % del modelo solo-Solana
def sal2(v, ent, p, tp, pf):
    for j in range(ent + 1, len(v)):
        c = v[j][4]; nx = v[j + 1][1] if j + 1 < len(v) else c
        if c >= tp * p or c < pf * p: return min(c, nx) / p
    return v[-1][4] / p
o("\n3) Rejilla de salidas en Solana (USD m1 | m2 | sin top3 m2). Positivo en ambas mitades = **")
for lab, S in (("BASE sin filtro", R), ("mejor 10 % modelo Solana", [r for r, sc in zip(R, s) if sc >= thr])):
    o(f"  {lab}:")
    for tp in (1.2, 1.3, 1.5, 2, 3, 5):
        for pf in (0.8, 0.65, 0.5):
            a = [usd(sal2(r["v"], r["ent"], r["p"], tp, pf)) for r in S if r["m1"]]; b = sorted((usd(sal2(r["v"], r["ent"], r["p"], tp, pf)) for r in S if not r["m1"]), reverse=True)
            mk = "**" if sum(a) > 0 and sum(b) > 0 else "  "
            o(f"   {mk}TP x{tp} / piso {round((pf-1)*100)} %: {sum(a):+.0f} | {sum(b):+.0f} | {sum(b[3:]):+.0f}")
open("datos/estudios/integral/solana_W_4dic.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out[-45:]))
