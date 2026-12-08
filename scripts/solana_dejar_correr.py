"""Dejar correr ganadoras (Fran 8-dic 12:34 UTC: "oportunidades sí hay ... corrige tu error y cambia tu enfoque"). Error detectado: todas las
simulaciones del ciclo de vida cortaban en x2 (NIS 8qaUqp… vendido en x2, luego x70). Aquí: mismas entradas (combinación y BASE sin filtro,
minutos 5..1440 desde la migración, universo Z+M sin sesgo) con salidas que dejan correr: trailing desde máximo por CIERRE, activado en x1,5 o x2,
piso antes de activar; mitad en x2 + resto trailing. Venta SIEMPRE pesimista: min(cierre, apertura siguiente). Costos 2, 3 y 6 %. Mitades por fecha
(cortes de la combinación en la 1.ª), sin top3, top3 auditados (pico por cierre). Salida: datos/estudios/integral/solana_dejar_correr.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
MINS = [5, 10, 15, 30, 60, 240, 1440]
MODO = os.environ.get("MODO", "bajo")  # bajo: MC<0,5M (como el ciclo de vida); alto: MC>=0,5M en m (los que ya suben)
SAL = [("TP x2 / piso -50 (referencia)", "tp", 2.0, 0.5, None), ("trail 30 desde x1,5 / piso -30", "tr", 1.5, 0.3, 0.3),
       ("trail 40 desde x1,5 / piso -40", "tr", 1.5, 0.4, 0.4), ("trail 50 desde x2 / piso -50", "tr", 2.0, 0.5, 0.5),
       ("trail 50 desde x2 / piso -30", "tr", 2.0, 0.3, 0.5), ("mitad en x2 + resto trail 50 / piso -50", "mx", 2.0, 0.5, 0.5),
       ("mitad en x2 + resto trail 50 / piso -30", "mx", 2.0, 0.3, 0.5)]
def bruto(s, k, tipo, act, F, Tr):
    """retorno bruto (sin costos) y pico por cierre"""
    o, c = s["o"], s["c"]; e = o[k + 1]
    r = c[k + 1:] / e; n = len(r); rm = np.maximum.accumulate(r)
    def venta(j): return (min(c[k + 1 + j], o[k + 2 + j]) if k + 2 + j < len(c) else c[k + 1 + j]) / e - 1
    if tipo == "tp":
        hit = np.flatnonzero((r >= act) | (r <= 1 - F))
        if not len(hit): return r[-1] - 1, rm[-1]
        j = hit[0]; return (act - 1 if r[j] >= act else venta(j)), rm[-1]
    pre = rm < act
    st = (pre & (r <= 1 - F)) | (~pre & (r <= rm * (1 - Tr)))
    hit = np.flatnonzero(st)
    R = venta(hit[0]) if len(hit) else r[-1] - 1
    if tipo == "mx":
        lleg = np.flatnonzero(r >= act)
        if len(lleg) and (not len(hit) or lleg[0] < hit[0]): R = 0.5 * (act - 1) + 0.5 * R
    return R, rm[-1]
F_ = []
for s in T:
    ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]
    if len(ts) < 3: continue
    t0 = ts[0]; o0 = o[0] if o[0] > 0 else c[0]
    for m in MINS:
        k = int(np.searchsorted(ts, t0 + 60 * m, side="right")) - 1
        if k < 0 or k + 1 >= len(ts) or ts[-1] < t0 + 60 * m or not o[k + 1] or o[k + 1] <= 0: continue
        w = slice(0, k + 1); mc_m = mc[k]
        if (MODO == "bajo" and mc_m >= 0.5) or (MODO == "alto" and mc_m < 0.5): continue
        r = dict(sub=c[k] / o0, ver=float((c[w] > o[w]).mean()) * 100, vmc=vo[w].sum() / (mc_m * 1e6) if mc_m > 0 else 0)
        res = {}
        for nom, tipo, act, F, Tr in SAL: res[nom] = bruto(s, k, tipo, act, F, Tr)
        F_.append(dict(tok=s["tok"], t0=t0, m=m, r=r, res=res, dias=(ts[-1] - ts[k]) / 86400))
fechas = sorted({f["t0"] for f in F_}); corte = fechas[len(fechas) // 2]
def st(L, nom, cost):
    v = sorted([20 * (f["res"][nom][0] - cost) for f in L], reverse=True)
    if not v: return "n 0"
    g = sum(x for x in v if x > 0); p = sum(x for x in v if x <= 0)
    return f"n {len(v)} gana {sum(x>0 for x in v)/len(v)*100:.0f} % gan {g:+.0f} pérd {p:+.0f} neto {g+p:+.0f} s3 {sum(v[3:]):+.0f}"
q(f"DEJAR CORRER [{MODO}] (Z+M sin sesgo, {len({f['tok'] for f in F_})} tokens, días de vela tras entrar mediana {np.median([f['dias'] for f in F_]):.1f}) | 20 USD | venta pesimista")
q(f"Mitades: 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª")
POS = []
for m in MINS:
    X = [f for f in F_ if f["m"] == m]; A = [f for f in X if f["t0"] < corte]
    if len(A) < 50: continue
    c1 = np.quantile([f["r"]["sub"] for f in A], .8); c2 = np.quantile([f["r"]["ver"] for f in A], .8); c3 = np.quantile([f["r"]["vmc"] for f in A], .4)
    Y = [f for f in X if f["r"]["sub"] >= c1 and f["r"]["ver"] >= c2 and f["r"]["vmc"] <= c3]
    for gnom, U in (("COMBINACIÓN", Y), ("BASE sin filtro", X)):
        a = [f for f in U if f["t0"] < corte]; b = [f for f in U if f["t0"] >= corte]
        q(""); q(f"=== MINUTO {m} | {gnom} | 1.ª n {len(a)} | 2.ª n {len(b)}")
        for nom, *_ in SAL:
            for cost in (0.02, 0.03, 0.06):
                na = sum(20 * (f["res"][nom][0] - cost) for f in a); nb = sum(20 * (f["res"][nom][0] - cost) for f in b)
                v3 = sorted([20 * (f["res"][nom][0] - cost) for f in U], reverse=True)
                ok = na > 0 and nb > 0 and sum(v3[3:]) > 0
                if cost == 0.03 or ok:
                    q(f"  {'★' if ok else ' '} {nom:42s} costos {cost*100:.0f} % | 1.ª {st(a, nom, cost)} || 2.ª {st(b, nom, cost)}")
                if ok: POS.append((m, gnom, nom, cost, U))
q(""); q(f"POSITIVAS en ambas mitades y sin top3 > 0: {len(POS)}")
for m, gnom, nom, cost, U in POS:
    top = sorted(U, key=lambda f: -f["res"][nom][0])[:3]
    q(f"  min {m} {gnom} | {nom} | costos {cost*100:.0f} % | top3: " + " ; ".join(f"{f['tok']} {20*(f['res'][nom][0]-cost):+.0f} USD pico cierre x{f['res'][nom][1]:.1f}" for f in top))
os.makedirs("datos/estudios/integral", exist_ok=True)
open(f"datos/estudios/integral/solana_dejar_correr_{MODO}.txt", "w").write("\n".join(O) + "\n")
