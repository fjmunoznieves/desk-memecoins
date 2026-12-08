"""Continuación desde 1M sobre universo SIN sesgo (Fran 8-dic 12:40 UTC). Z (mig180, migraciones al azar 180 d) + M (grabador): entrada en la
apertura de la vela siguiente al 1.er CIERRE con MC >= NIVEL (vela anterior bajo el nivel). Se sabe en el momento: no mira el futuro.
Salidas en cierres, venta pesimista min(cierre, apertura siguiente); costos 2/3/6 %; 20 USD. Mitades por fecha, sin top3.
Salida: datos/estudios/integral/solana_cruce_1m.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
SAL = [("TP x2 / piso -50", "tp", 2.0, 0.5, None), ("TP x1,5 / piso -25", "tp", 1.5, 0.25, None), ("TP +20 % / piso -15", "tp", 1.2, 0.15, None),
       ("trail 30 desde x1,3 / piso -30", "tr", 1.3, 0.3, 0.3), ("trail 40 desde x1,5 / piso -40", "tr", 1.5, 0.4, 0.4)]
def sal(o, c, k, tipo, a, F, Tr):
    e = o[k]; r = c[k:] / e; rm = np.maximum.accumulate(r)
    def venta(j): return (min(c[k + j], o[k + j + 1]) if k + j + 1 < len(c) else c[k + j]) / e - 1
    if tipo == "tp":
        h = np.flatnonzero((r >= a) | (r <= 1 - F))
        return (r[-1] - 1) if not len(h) else (a - 1 if r[h[0]] >= a else venta(h[0]))
    pre = rm < a; h = np.flatnonzero((pre & (r <= 1 - F)) | (~pre & (r <= rm * (1 - Tr))))
    return venta(h[0]) if len(h) else r[-1] - 1
q(f"CRUCE DE NIVEL Y CONTINUACIÓN (Z+M sin sesgo, {len(T)} tokens con velas) | entrada vela siguiente al 1.er cierre sobre el nivel | venta pesimista")
NIVS = [float(x) for x in os.environ.get("NIVELES", "0.5,1,2").split(",")]
for NIV in NIVS:
    E = []
    for s in T:
        o, c, mc, ts = s["o"], s["c"], s["mc"], s["ts"]
        x = np.flatnonzero((mc[1:] >= NIV) & (mc[:-1] < NIV))
        if not len(x): continue
        k = x[0] + 2
        if k >= len(c) - 1 or o[k] <= 0: continue
        E.append(dict(tok=s["tok"], u=s["u"], t=ts[k], min_desde_mig=(ts[k] - ts[0]) / 60, pico=float(c[k:].max() / o[k]), fin=float(c[-1] / o[k]),
                      res={n: sal(o, c, k, *z) for n, *z in SAL}))
    q(""); q(f"=== NIVEL {NIV} M | cruces {len(E)} (Z {sum(e['u']=='Z' for e in E)}, M {sum(e['u']=='M' for e in E)}) | minutos desde migración mediana {np.median([e['min_desde_mig'] for e in E]) if E else 0:.0f}")
    if not E: continue
    q(f"    pico por cierre tras entrar: x2+ {sum(e['pico']>=2 for e in E)} | x1,5+ {sum(e['pico']>=1.5 for e in E)} | último cierre < x0,5: {sum(e['fin']<0.5 for e in E)}")
    E.sort(key=lambda e: e["t"]); corte = E[len(E) // 2]["t"]
    for n, *_ in SAL:
        for cost in (0.02, 0.06):
            lin = []
            for L in ([e for e in E if e["t"] < corte], [e for e in E if e["t"] >= corte]):
                v = sorted([20 * (e["res"][n] - cost) for e in L], reverse=True); g = sum(z for z in v if z > 0); p = sum(z for z in v if z <= 0)
                lin.append(f"n {len(v)} gana {sum(z>0 for z in v)/max(1,len(v))*100:.0f} % gan {g:+.0f} pérd {p:+.0f} neto {g+p:+.0f} s3 {sum(v[3:]):+.0f}")
            q(f"  {n:32s} costos {cost*100:.0f} % | 1.ª {lin[0]} || 2.ª {lin[1]}")
    for e in sorted(E, key=lambda e: -e["pico"])[:3]: q(f"    top pico: {e['tok']} x{e['pico']:.1f} https://dexscreener.com/solana/{e['tok']}")
os.makedirs("datos/estudios/integral", exist_ok=True)
open(os.environ.get("OUT", "datos/estudios/integral/solana_cruce_1m.txt"), "w").write("\n".join(O) + "\n")
