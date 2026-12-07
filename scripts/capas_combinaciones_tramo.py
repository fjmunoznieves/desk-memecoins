"""Fran 7-dic 15:12 UTC: en cada tramo de MC, TODAS las combinaciones de capas (el orden no cambia el resultado: las capas se exigen juntas).
Capas: las 5 de Blip + 'liq > MC' (alternativa a liq/MC 15-35 %; nunca las dos juntas). Mismo universo y medición que capas_por_tramo.py (velas 1 h).
Muestra por tramo todas las combinaciones con n >= 5, ordenadas por NETO, con ganancias/pérdidas aparte, sin top3 y mitades. Salida: datos/estudios/integral/capas_combinaciones_tramo.txt"""
import itertools
src = open("scripts/capas_por_tramo.py").read()
exec(src[:src.index('p("CAPAS POR TRAMO')])
CAPS = CAP + [("liq>MC", lambda r, mc, lq: lq / mc > 1)]
NOM = ["edad<=1h", "liq15-35%", "c1>=100", "hold>=100", "bs>=1,5", "liq>MC"]
p("TODAS LAS COMBINACIONES DE CAPAS POR TRAMO (velas 1 h, TP x2/-50, 20 USD, 6 % costos; n >= 5; ordenadas por NETO)")
for lo, hi, et in TR:
    vis = set(); U = []
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in vis or not (lo <= mc < hi) or lq < 15000 or t not in Vd: continue
        vis.add(t); m = medir(Vd[t], ts)
        if m is not None: U.append((m, ts, [f(r, mc, lq) for _, f in CAPS]))
    R = []
    for k in range(1, 7):
        for comb in itertools.combinations(range(6), k):
            if 1 in comb and 5 in comb: continue
            S = [x for x in U if all(x[2][i] for i in comb)]
            if len(S) < 5: continue
            u = [x[0] for x in S]; S2 = sorted(S, key=lambda x: x[1]); h = len(S) // 2
            R.append((sum(u), " + ".join(NOM[i] for i in comb), len(u), sum(v > 0 for v in u), sum(v for v in u if v > 0), sum(v for v in u if v <= 0),
                      sum(sorted(u)[:-3]), sum(x[0] for x in S2[:h]), sum(x[0] for x in S2[h:])))
    R.sort(reverse=True); pos = [x for x in R if x[0] > 0]
    p(f"\nTRAMO {et}: BASE n {len(U)} neto {sum(x[0] for x in U):+.0f} | combinaciones probadas con n>=5: {len(R)} | con neto positivo: {len(pos)} | positivas y sin top3 > 0 y ambas mitades > 0: {sum(1 for x in pos if x[6] > 0 and x[7] > 0 and x[8] > 0)}")
    for x in R[:8]:
        p(f"  {x[1]:<42} n {x[2]:>3} | ganan {x[3]:>3} ({100*x[3]/x[2]:3.0f} %) | gan {x[4]:+7.1f} | pierd {x[5]:+8.1f} | NETO {x[0]:+8.1f} | sin top3 {x[6]:+7.1f} | mitades {x[7]:+.0f}/{x[8]:+.0f}")
open("datos/estudios/integral/capas_combinaciones_tramo.txt", "w").write("\n".join(out) + "\n")
