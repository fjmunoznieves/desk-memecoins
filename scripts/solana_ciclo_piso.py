"""Piso más corto sobre la combinación del ciclo de vida (Fran OK 8-dic 12:26 UTC). Combinación: subida>=p80, verdes>=p80, vol/MC<=p40
(cortes de la 1.ª mitad). TP x2 en cierre; piso -P % en cierre, llenado min(cierre, apertura siguiente) = pesimista; 6 % costos, 20 USD.
Se elige el piso en la 1.ª mitad y se reporta la 2.ª. BASE sin filtro al lado. Salida: datos/estudios/integral/solana_ciclo_piso.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
PISOS = [0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
MINS = [5, 10, 15, 30]
def sim(s, k, p):
    o, c = s["o"], s["c"]
    if k + 1 >= len(c): return None
    e = o[k + 1]
    if not e or e <= 0: return None
    for j in range(k + 1, len(c)):
        if c[j] >= 2 * e: return 1 - COST, j - k
        if c[j] <= (1 - p) * e:
            f = min(c[j], o[j + 1]) if j + 1 < len(c) else c[j]
            return f / e - 1 - COST, j - k
    return c[-1] / e - 1 - COST, len(c) - 1 - k
F = []
for s in T:
    ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]
    if len(ts) < 3: continue
    t0 = ts[0]; o0 = o[0] if o[0] > 0 else c[0]
    for m in MINS:
        k = int(np.searchsorted(ts, t0 + 60 * m, side="right")) - 1
        if k < 0 or k + 1 >= len(ts) or ts[-1] < t0 + 60 * m: continue
        w = slice(0, k + 1); mc_m = mc[k]
        if mc_m >= 0.5: continue
        r = dict(sub=c[k] / o0, ver=float((c[w] > o[w]).mean()) * 100, vmc=vo[w].sum() / (mc_m * 1e6) if mc_m > 0 else 0)
        F.append(dict(tok=s["tok"], sym=s.get("sym", ""), t0=t0, m=m, r=r, res={p: sim(s, k, p) for p in PISOS}))
fechas = sorted({f["t0"] for f in F}); corte = fechas[len(fechas) // 2]
def stats(L, p):
    v = [20 * f["res"][p][0] for f in L if f["res"][p]]
    if not v: return "n 0"
    g = sum(x for x in v if x > 0); pe = sum(x for x in v if x <= 0); vs = sorted(v, reverse=True)
    tp = sum(1 for f in L if f["res"][p] and f["res"][p][0] > 0.9)
    return f"n {len(v)} x2 {tp/len(v)*100:.0f} % gan {g:+.0f} pérd {pe:+.0f} neto {g+pe:+.0f} s3 {sum(vs[3:]):+.0f}"
q(f"PISO MÁS CORTO sobre combinación ciclo de vida (Z+M sin sesgo, {len({f['tok'] for f in F})} tokens) | TP x2, piso en cierre con llenado pesimista, costos {COST*100:.0f} %, 20 USD")
q(f"Mitades: 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª | equilibrio de acierto x2 según piso P: (P+6 %)/(100 %+P) aprox")
for m in MINS:
    X = [f for f in F if f["m"] == m]; A = [f for f in X if f["t0"] < corte]
    c1 = np.quantile([f["r"]["sub"] for f in A], .8); c2 = np.quantile([f["r"]["ver"] for f in A], .8); c3 = np.quantile([f["r"]["vmc"] for f in A], .4)
    Y = [f for f in X if f["r"]["sub"] >= c1 and f["r"]["ver"] >= c2 and f["r"]["vmc"] <= c3]
    q(""); q(f"=== MINUTO {m} | combinación n {len(Y)} (1.ª {sum(f['t0']<corte for f in Y)}, 2.ª {sum(f['t0']>=corte for f in Y)})")
    mejor = None
    for p in PISOS:
        a = [f for f in Y if f["t0"] < corte]; b = [f for f in Y if f["t0"] >= corte]
        na = sum(20 * f["res"][p][0] for f in a if f["res"][p])
        if mejor is None or na > mejor[1]: mejor = (p, na)
        q(f"  piso -{p*100:.0f} % (eq ~{(p+.06)/(1+p)*100:.0f} %) | 1.ª {stats(a, p)} || 2.ª {stats(b, p)}")
        q(f"        BASE sin filtro, todos en m: 1.ª {stats([f for f in X if f['t0']<corte], p)} || 2.ª {stats([f for f in X if f['t0']>=corte], p)}")
    p = mejor[0]; b = [f for f in Y if f["t0"] >= corte and f["res"][p]]
    q(f"  ELEGIDO en 1.ª mitad: piso -{p*100:.0f} % -> 2.ª mitad (fuera de muestra): {stats(b, p)}")
    top = sorted(b, key=lambda f: -f["res"][p][0])[:3]
    for f in top: q(f"     top 2.ª: {f['sym']} {f['tok']} {20*f['res'][p][0]:+.1f} USD en {f['res'][p][1]} velas https://dexscreener.com/solana/{f['tok']}")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/solana_ciclo_piso.txt", "w").write("\n".join(O) + "\n")
