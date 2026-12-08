"""Metas cortas (+10..+100 %) x pisos (-10..-50 %) sobre la combinación del ciclo de vida y BASE (Fran 8-dic 12:28 UTC: "por lo menos 10, 20, 30 %
por entrada"; "cuáles son los que caen"). Entrada apertura vela siguiente; TP en máximo de la vela (optimista) y en cierre (pesimista); piso en cierre,
llenado min(cierre, apertura siguiente); 6 % costos, 20 USD. Combo elegido en 1.ª mitad y probado en 2.ª. Perfil de las que caen vs las que ganan.
Salida: datos/estudios/integral/solana_ciclo_metas.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
src = src.replace("vo=a[:, 5], mc=", "vo=a[:, 5], h=np.minimum(a[:, 2], 2 * np.maximum(a[:, 1], a[:, 4])), mc=")
assert "h=np.minimum" in src
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
TPS = [0.10, 0.20, 0.30, 0.50, 1.00]; PIS = [0.10, 0.15, 0.20, 0.30, 0.50]; MINS = [5, 10, 15, 30]
def sim(s, k, tp, p, opt):
    o, c, h = s["o"], s["c"], s["h"]
    e = o[k + 1]
    if not e or e <= 0: return None
    for j in range(k + 1, len(c)):
        if (h[j] if opt else c[j]) >= (1 + tp) * e: return tp - COST
        if c[j] <= (1 - p) * e:
            f = min(c[j], o[j + 1]) if j + 1 < len(c) else c[j]
            return f / e - 1 - COST
    return c[-1] / e - 1 - COST
F = []
for s in T:
    ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]
    if len(ts) < 3: continue
    t0 = ts[0]; o0 = o[0] if o[0] > 0 else c[0]
    for m in MINS:
        k = int(np.searchsorted(ts, t0 + 60 * m, side="right")) - 1
        if k < 0 or k + 1 >= len(ts) or ts[-1] < t0 + 60 * m: continue
        if not o[k + 1] or o[k + 1] <= 0: continue
        w = slice(0, k + 1); mc_m = mc[k]
        if mc_m >= 0.5: continue
        mxc = c[w].max()
        r = dict(sub=c[k] / o0, ver=float((c[w] > o[w]).mean()) * 100, vmc=vo[w].sum() / (mc_m * 1e6) if mc_m > 0 else 0,
                 caida=(c[k] / mxc - 1) * 100, mc=mc_m, vol5=vo[(ts >= ts[k] - 300) & (np.arange(len(ts)) <= k)].sum() / max(1e-9, vo[w].sum()),
                 velas=(k + 1) / max(1, m), gap=o[k + 1] / c[k] - 1)
        res = {(tp, p, opt): sim(s, k, tp, p, opt) for tp in TPS for p in PIS for opt in (0, 1)}
        F.append(dict(tok=s["tok"], t0=t0, m=m, r=r, res=res))
fechas = sorted({f["t0"] for f in F}); corte = fechas[len(fechas) // 2]
def st(L, key):
    v = [20 * f["res"][key] for f in L if f["res"][key] is not None]
    if not v: return (0, 0, 0, 0, 0, 0)
    g = sum(x for x in v if x > 0); pe = sum(x for x in v if x <= 0); vs = sorted(v, reverse=True)
    return (len(v), sum(x > 0 for x in v) / len(v) * 100, g, pe, g + pe, sum(vs[3:]))
fmt = lambda t: f"n {t[0]} gana {t[1]:.0f} % gan {t[2]:+.0f} pérd {t[3]:+.0f} neto {t[4]:+.0f} s3 {t[5]:+.0f}"
q(f"METAS CORTAS x PISOS (Z+M sin sesgo, {len({f['tok'] for f in F})} tokens) | costos {COST*100:.0f} %, 20 USD | 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª")
q("TP opt = toca la meta en el máximo de la vela (venta al nivel); TP pes = solo si CIERRA sobre la meta. Piso siempre en cierre con llenado pesimista.")
for m in MINS:
    X = [f for f in F if f["m"] == m]; A = [f for f in X if f["t0"] < corte]
    c1 = np.quantile([f["r"]["sub"] for f in A], .8); c2 = np.quantile([f["r"]["ver"] for f in A], .8); c3 = np.quantile([f["r"]["vmc"] for f in A], .4)
    Y = [f for f in X if f["r"]["sub"] >= c1 and f["r"]["ver"] >= c2 and f["r"]["vmc"] <= c3]
    for nom, U in (("COMBINACIÓN", Y), ("BASE sin filtro", X)):
        a = [f for f in U if f["t0"] < corte]; b = [f for f in U if f["t0"] >= corte]
        q(""); q(f"=== MINUTO {m} | {nom} | 1.ª n {len(a)} 2.ª n {len(b)}")
        pos = []
        for opt in (1, 0):
            for tp in TPS:
                for p in PIS:
                    ta, tb = st(a, (tp, p, opt)), st(b, (tp, p, opt))
                    if ta[4] > 0 and tb[4] > 0: pos.append((tp, p, opt, ta, tb))
            mej = max(((tp, p) for tp in TPS for p in PIS), key=lambda z: st(a, (z[0], z[1], opt))[4])
            tb = st(b, (mej[0], mej[1], opt))
            q(f"  TP {'opt' if opt else 'pes'}: mejor en 1.ª = meta +{mej[0]*100:.0f} % piso -{mej[1]*100:.0f} % | 1.ª {fmt(st(a,(mej[0],mej[1],opt)))} || 2.ª (fuera de muestra) {fmt(tb)}")
        q(f"  combinaciones meta/piso positivas en AMBAS mitades: {len(pos)} de {2*len(TPS)*len(PIS)}")
        for tp, p, opt, ta, tb in sorted(pos, key=lambda z: -min(z[3][4], z[4][4]))[:5]:
            q(f"    +{tp*100:.0f}/-{p*100:.0f} {'opt' if opt else 'pes'} | 1.ª {fmt(ta)} || 2.ª {fmt(tb)}")
    # quién cae: meta +20 / piso -15 pesimista, combinación
    key = (0.20, 0.15, 0)
    W = [f for f in Y if f["res"][key] is not None and f["res"][key] > 0]; Lz = [f for f in Y if f["res"][key] is not None and f["res"][key] <= 0]
    if W and Lz:
        perd = np.array([f["res"][key] + COST for f in Lz])
        q(f"  QUIÉN CAE (combinación, meta +20 / piso -15 en cierre): ganan {len(W)} caen {len(Lz)} | pérdida mediana de las que caen {np.median(perd)*100:.0f} % | caen peor que -30 %: {(perd < -0.30).mean()*100:.0f} %")
        for nr in ["sub", "ver", "vmc", "caida", "mc", "vol5", "velas", "gap"]:
            q(f"     {nr:6s} mediana ganan {np.median([f['r'][nr] for f in W]):.3g} | caen {np.median([f['r'][nr] for f in Lz]):.3g}")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/solana_ciclo_metas.txt", "w").write("\n".join(O) + "\n")
