"""Auditoría de la combinación positiva (puntaje_rejilla.py): a los 5 min, mejor 15 % por puntaje, TP x2 piso -35 % (y -25 %).
1) Venta del TP también al peor entre cierre y apertura siguiente (más conservador). 2) Lista de entradas de m2 con contrato, cadena,
resultado. 3) Sin BSC/Robinhood (dudosos). 4) Por día. Paper."""
import runpy, io, contextlib, statistics as st, collections, datetime as dt
import numpy as np
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_rejilla.py")
filas, corte, modelo, KFold, tope = g["filas"], g["corte"], g["modelo"], g["KFold"], g["tope"]
usd = lambda m: 20 * m * 0.94 - 20
def salida(v, ent, p_in, tp, piso, conserv):
    for j in range(ent + 1, len(v)):
        c = v[j][4]; nx = v[j + 1][1] if j + 1 < len(v) else c
        if c >= tp * p_in: return v[ent][0], v[j][0], (min(c, nx) if conserv else c) / p_in, "TP"
        if c < (1 - piso) * p_in: return v[ent][0], v[j][0], min(c, nx) / p_in, "piso"
    return v[ent][0], v[-1][0], v[-1][4] / p_in, "fin 24 h"
X, Y, INFO = filas(5); keys = list(X[0].keys())
A = np.array([[np.nan if x[k] is None else float(x[k]) for k in keys] for x in X]); y = np.array(Y, dtype=int)
m1 = np.array([i["e"]["ts"] < corte for i in INFO]); m2 = ~m1
i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
for tr, te in KFold(5, shuffle=True, random_state=0).split(i1): s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
mod = modelo().fit(A[m1], y[m1]); s2 = mod.predict_proba(A[m2])[:, 1]; thr = np.quantile(s1, 0.85)
out = []; p = out.append
p(f"Corte del puntaje (fijado en m1): {thr:.3f}. Entradas m1 {int((s1 >= thr).sum())}, m2 {int((s2 >= thr).sum())}.")
for piso in (0.35, 0.25):
    for conserv in (False, True):
        for nom, I, S in (("m1", [INFO[i] for i in i1], s1), ("m2", [i for i, b in zip(INFO, m2) if b], s2)):
            L = [(i, salida(i["v"], i["ent"], i["p_in"], 2.0, piso, conserv)) for i, s in zip(I, S) if s >= thr]
            u = sorted((usd(x[2]) for _, x in L), reverse=True)
            sol = [usd(x[2]) for i, x in L if i["e"]["cad"] == "solana"]
            dias = collections.Counter(dt.datetime.fromtimestamp(i["e"]["ts"], dt.UTC).date() for i, _ in L)
            p(f"  piso -{int(piso*100)} % | TP {'conservador' if conserv else 'al cierre'} | {nom} n {len(L)} | {sum(u):+.0f} | sin top3 {sum(u[3:]):+.0f} | tope {tope([(x[0], x[1], usd(x[2])) for _, x in L])[0]:+.0f} | solo Solana {sum(sol):+.0f} (n {len(sol)}) | gana {sum(v > 0 for v in u)/len(u)*100:.0f} % | días {len(dias)} ({len(L)/max(len(dias),1):.1f}/día)")
p("\nEntradas de m2 (piso -35 %, TP conservador):")
I2 = [i for i, b in zip(INFO, m2) if b]
L = sorted([(i, salida(i["v"], i["ent"], i["p_in"], 2.0, 0.35, True), s) for i, s in zip(I2, s2) if s >= thr], key=lambda z: z[0]["e"]["ts"])
for i, x, s in L:
    e = i["e"]
    p(f"  {dt.datetime.fromtimestamp(e['ts'], dt.UTC):%d-%b %H:%M} | {e.get('sym')} | {e['cad']} | {e['tok']} | MC al verlo {e['mc']/1e3:.0f}k | puntaje {s:.2f} | {x[3]} x{x[2]:.2f} | {usd(x[2]):+.1f} USD")
open("datos/estudios/integral/puntaje_auditoria_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
