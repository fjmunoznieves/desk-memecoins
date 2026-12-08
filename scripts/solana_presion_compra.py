"""Presión de compra y holders (pedido de Fran 18-nov "qué provoca el impulso: holders, presión de compra", retomado 8-dic). Datos:
datos/liquidez_seguimiento.tsv (liquidez.py, fotos ~horarias desde 18-nov: holders, compras/ventas 1 h y 24 h, MC, liq) de tokens Solana en
seguimiento. Cada foto es un punto de decisión con datos SOLO hasta ese momento; resultado con fotos POSTERIORES (granularidad ~1 h, aproximado):
x2 de MC antes de caer a 0,65x (-35 %) dentro de 24 h. Una entrada por token por día (la 1.ª foto que cumple). Mitades por fecha; quintiles cortados
en la 1.ª mitad. USD aproximado: 20 USD, TP x2 = +17,6, piso = -35 % y costos 6 % (-8,5), sin resolver en 24 h = último MC/entrada.
Salida: datos/estudios/integral/solana_presion_compra.txt"""
import csv, collections, numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
f = lambda x: float(x) if x not in ("", "None", None) else np.nan
R = [r for r in csv.DictReader(open("datos/liquidez_seguimiento.tsv"), delimiter="\t") if not r["token"].startswith("0x")]
T = collections.defaultdict(list)
for r in R: T[r["token"]].append((float(r["ts"]), f(r["mc"]), f(r["holders"]), f(r["compras_1h"]), f(r["ventas_1h"]), f(r["compras_24h"]), f(r["ventas_24h"]), f(r["liq"]), f(r["vol1h"]), r["sym"]))
E = []
for tok, L in T.items():
    L.sort(); dias = set()
    for i, (t, mc, ho, c1, v1, c24, v24, liq, vol1, sym) in enumerate(L):
        if not mc > 0 or i == 0: continue
        d = time.strftime("%Y-%m-%d", time.gmtime(t))
        if d in dias: continue
        prev = [x for x in L[:i] if t - 7200 <= x[0] <= t - 2400]; prev6 = [x for x in L[:i] if t - 6 * 3600 - 1800 <= x[0] <= t - 5 * 3600]
        fut = [x for x in L[i + 1:] if x[0] <= t + 86400 and x[1] > 0]
        if not fut: continue
        dias.add(d)
        res = None
        for x in fut:
            if x[1] >= 2 * mc: res = 17.6; break
            if x[1] <= 0.65 * mc: res = 20 * (x[1] / mc) * 0.94 - 20; break
        if res is None: res = 20 * (fut[-1][1] / mc) * 0.94 - 20
        r = {"compras/ventas 1 h": c1 / v1 if v1 and v1 > 0 else np.nan, "compras/ventas 24 h": c24 / v24 if v24 and v24 > 0 else np.nan,
             "compras 1 h / promedio hora 24 h": c1 / (c24 / 24) if c24 and c24 > 0 else np.nan,
             "holders cambio 1 h (%)": (ho / prev[-1][2] - 1) * 100 if prev and prev[-1][2] and ho == ho else np.nan,
             "holders cambio 6 h (%)": (ho / prev6[-1][2] - 1) * 100 if prev6 and prev6[-1][2] and ho == ho else np.nan,
             "MC cambio 1 h (%)": (mc / prev[-1][1] - 1) * 100 if prev and prev[-1][1] else np.nan,
             "compras 1 h": c1, "MC (k)": mc / 1e3, "liq/MC (%)": liq / mc * 100 if liq == liq else np.nan, "vol 1 h / MC (%)": vol1 / mc * 100 if vol1 == vol1 else np.nan}
        E.append(dict(tok=tok, sym=sym, t=t, r=r, usd=res, x2=res > 17))
E.sort(key=lambda e: e["t"]); corte = E[len(E) // 2]["t"]
A = [e for e in E if e["t"] < corte]; B = [e for e in E if e["t"] >= corte]
def st(L):
    v = sorted([e["usd"] for e in L], reverse=True); g = sum(x for x in v if x > 0); p = sum(x for x in v if x <= 0)
    return f"n {len(v)} x2 {sum(e['x2'] for e in L)/max(1,len(L))*100:.0f} % gan {g:+.0f} pérd {p:+.0f} neto {g+p:+.0f} s3 {sum(v[3:]):+.0f}"
q(f"PRESIÓN DE COMPRA Y HOLDERS (Solana en seguimiento, liquidez.py desde 18-nov) | tokens {len(T)} | entradas (1/token/día) {len(E)}")
q(f"Mitades: 1.ª < {time.strftime('%Y-%m-%d %H:%M', time.gmtime(corte))} <= 2.ª | resultado con fotos ~horarias (aproximado, sin auditar GT)")
q(f"BASE sin filtro: 1.ª {st(A)} || 2.ª {st(B)}")
q("Quintiles (corte en 1.ª): ★ = neto >0 en ambas mitades y n>=20 c/u")
for nr in E[0]["r"]:
    xa = [e["r"][nr] for e in A if np.isfinite(e["r"][nr])]
    if len(xa) < 60: q(f"  {nr}: pocos datos ({len(xa)})"); continue
    qs = np.quantile(xa, [.2, .4, .6, .8]); lin = []
    for i in range(5):
        lo = -np.inf if i == 0 else qs[i - 1]; hi = np.inf if i == 4 else qs[i]
        a = [e for e in A if lo < e["r"][nr] <= hi]; b = [e for e in B if lo < e["r"][nr] <= hi]
        if not a or not b: continue
        na = sum(e["usd"] for e in a); nb = sum(e["usd"] for e in b)
        s = "★" if na > 0 and nb > 0 and len(a) >= 20 and len(b) >= 20 else " "
        lin.append(f"Q{i+1}{s}({lo:.3g}..{hi:.3g}] n {len(a)}/{len(b)} x2 {np.mean([e['x2'] for e in a])*100:.0f}/{np.mean([e['x2'] for e in b])*100:.0f} % {na:+.0f}/{nb:+.0f}")
    q(f"  {nr}: " + " | ".join(lin))
q(""); q("PERFIL (medianas) x2 vs no")
for nr in E[0]["r"]:
    a = [e["r"][nr] for e in E if e["x2"] and np.isfinite(e["r"][nr])]; b = [e["r"][nr] for e in E if not e["x2"] and np.isfinite(e["r"][nr])]
    if a and b: q(f"  {nr:36s} x2 {np.median(a):.3g} (n {len(a)}) | no {np.median(b):.3g} (n {len(b)})")
open("datos/estudios/integral/solana_presion_compra.txt", "w").write("\n".join(O) + "\n")
