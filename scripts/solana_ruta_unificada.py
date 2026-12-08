"""Estudio unificado de ruta (Fran 8-dic 13:01 UTC: "deberían ser parte de tu estudio unificado"). Universo Z+M sin sesgo (todas las
migraciones, también las que mueren antes de 0,1M). Para cada token se reconstruye la ruta por niveles 0,05-0,9M (minutos para llegar a cada
nivel desde la migración y desde el nivel anterior, caída máxima en el camino, velas verdes, vol/MC, vol últimos 5 min). En cada CRUCE de nivel
(vela anterior debajo) se mide si sigue: llega a x1,5 antes de -25 % y TP x2 antes de -50 (cierres, venta pesimista, costos 2 %, 20 USD).
Rasgos: quintiles cortados en la 1.ª mitad por fecha, probados en la 2.ª. Todos los cruces juntos (cada token aporta un cruce por nivel) y por tramo.
Contraste: los que mueren antes de 0,1M, cómo eran al pasar 0,05M frente a los que siguieron.
Salida: datos/estudios/integral/solana_ruta_unificada.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
NIV = [0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]; COSTO = 0.02
def sal(o, c, k, a, F):
    e = o[k]; r = c[k:] / e; h = np.flatnonzero((r >= a) | (r <= 1 - F))
    if not len(h): return r[-1] - 1 - COSTO
    j = h[0]
    if r[j] >= a: return a - 1 - COSTO
    return (min(c[k + j], o[k + j + 1]) if k + j + 1 < len(c) else c[k + j]) / e - 1 - COSTO
E = []; muertos = 0
for s in T:
    o, c, mc, ts, vo = s["o"], s["c"], s["mc"], s["ts"], s["vo"]
    if len(c) < 3: continue
    if mc.max() < 0.1: muertos += 1
    prev_t = ts[0]
    for i, N in enumerate(NIV):
        x = np.flatnonzero((mc[1:] >= N) & (mc[:-1] < N))
        if not len(x): break
        k0 = x[0] + 1; k = k0 + 1
        if k >= len(c) - 1 or o[k] <= 0: break
        w = slice(0, k0 + 1); mx = np.maximum.accumulate(c[w]); dd = float((c[w] / mx).min() - 1) * 100
        r = {"min desde migración": (ts[k0] - ts[0]) / 60, "min desde nivel anterior": (ts[k0] - prev_t) / 60, "caída máx en el camino (%)": dd,
             "velas verdes (%)": float((c[w] > o[w]).mean()) * 100, "vol acumulado / MC": vo[w].sum() / (mc[k0] * 1e6),
             "vol últimos 5 min / total": vo[(ts >= ts[k0] - 300) & (np.arange(len(ts)) <= k0)].sum() / max(1e-9, vo[w].sum()),
             "velas con trades / min": (k0 + 1) / max(1, (ts[k0] - ts[0]) / 60 + 1)}
        fut = mc[k:].max()
        E.append(dict(tok=s["tok"], t=ts[0], niv=N, r=r, sigue=fut >= 2 * mc[k0], muere=c[-1] / o[k] < 0.5,
                      u15=sal(o, c, k, 1.5, 0.25), u2=sal(o, c, k, 2.0, 0.5)))
        prev_t = ts[k0]
corte = sorted({e["t"] for e in E})[len({e["t"] for e in E}) // 2]
q(f"RUTA UNIFICADA (Z+M sin sesgo, {len(T)} tokens; {muertos} nunca llegan a 0,1M) | cruces evaluados {len(E)} | costos {COSTO*100:.0f} %, 20 USD, venta pesimista")
q(f"Mitades por fecha de migración: 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª | SIGUE = MC llega a 2x el del cruce | USD x1,5/-25 y x2/-50")
q(""); q("EMBUDO por nivel: cruces | sigue (x2 MC) | termina < mitad | neto x1,5/-25 | neto x2/-50")
for N in NIV:
    L = [e for e in E if e["niv"] == N]
    if L: q(f"  {N:4.2f}M: {len(L):5d} | {sum(e['sigue'] for e in L)/len(L)*100:3.0f} % | {sum(e['muere'] for e in L)/len(L)*100:3.0f} % | {sum(20*e['u15'] for e in L):+7.0f} | {sum(20*e['u2'] for e in L):+7.0f}")
def tabla(L, titulo):
    A = [e for e in L if e["t"] < corte]; B = [e for e in L if e["t"] >= corte]
    bA = np.mean([e["sigue"] for e in A]) if A else 0; bB = np.mean([e["sigue"] for e in B]) if B else 0
    q(""); q(f"=== {titulo} | n {len(L)} (1.ª {len(A)} 2.ª {len(B)}) | base sigue {bA*100:.0f} / {bB*100:.0f} % | ★ = USD x1,5/-25 >0 en ambas mitades y n>=20 c/u")
    stars = []
    for nr in L[0]["r"]:
        qs = np.quantile([e["r"][nr] for e in A], [.2, .4, .6, .8]); lin = []
        for i in range(5):
            lo = -np.inf if i == 0 else qs[i - 1]; hi = np.inf if i == 4 else qs[i]
            a = [e for e in A if lo < e["r"][nr] <= hi]; b = [e for e in B if lo < e["r"][nr] <= hi]
            if not a or not b: continue
            ua = sum(20 * e["u15"] for e in a); ub = sum(20 * e["u15"] for e in b)
            st = "★" if ua > 0 and ub > 0 and len(a) >= 20 and len(b) >= 20 else " "
            if st == "★": stars.append((nr, lo, hi))
            lin.append(f"Q{i+1}{st}({lo:.3g}..{hi:.3g}] sigue {np.mean([e['sigue'] for e in a])*100:.0f}/{np.mean([e['sigue'] for e in b])*100:.0f} % USD {ua:+.0f}/{ub:+.0f}")
        q(f"  {nr}: " + " | ".join(lin))
    return stars
S_all = tabla(E, "TODOS LOS CRUCES 0,05-0,9M juntos")
for lo_, hi_ in ((0.05, 0.1), (0.15, 0.3), (0.4, 0.9)):
    tabla([e for e in E if lo_ <= e["niv"] <= hi_], f"TRAMO {lo_}-{hi_}M")
q(""); q("CONTRASTE al cruzar 0,05M (medianas): llegan a 0,1M vs mueren antes")
L = [e for e in E if e["niv"] == 0.05]; up = {e["tok"] for e in E if e["niv"] == 0.1}
for nr in L[0]["r"]:
    a = [e["r"][nr] for e in L if e["tok"] in up]; b = [e["r"][nr] for e in L if e["tok"] not in up]
    q(f"  {nr:30s} llegan {np.median(a):.3g} (n {len(a)}) | mueren {np.median(b):.3g} (n {len(b)})")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/solana_ruta_unificada.txt", "w").write("\n".join(O) + "\n")
