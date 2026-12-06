"""Cruce integral (Fran 6-dic 10:03 UTC): las 3 reglas de rango congeladas × temperatura del mercado (DefiLlama, por día, SOLO días previos al cruce).
Universos: C (tokens de billeteras A, 180 días, SESGADO), V (escaneo, sesgo de supervivencia), M (migraciones grabador, sin sesgo).
Cortes de terciles fijados en C; mismo corte aplicado a V y M. Descriptivo; no cambia las reglas. Salida integral/solana_rango_temperatura.txt"""
import os, io, contextlib, json, bisect
import numpy as np
os.environ["SALIDA"] = "/dev/null"
src = open("scripts/solana_rango.py").read()
pre = src[src.index("import os"):src.index("CAND = []")]
SS = {}
for U in ("C", "VM"):
    os.environ["UNIV"] = U
    g = {}
    with contextlib.redirect_stdout(io.StringIO()): exec(pre, g)
    SS[U] = g
TD = "datos/estudios/temperatura/"
def serie(f):
    d = json.load(open(TD + f)); return sorted((int(t), float(v)) for t, v in d["totalDataChart"])
SER = {"pumpfun_vol": serie("pumpfun_vol.json"), "pumpswap_vol": serie("pumpswap_vol.json"), "dex_solana_vol": serie("dex_solana.json"), "bonk_vol": serie("bonk_vol.json")}
sp = json.load(open(TD + "sol_precio.json"))["coins"]["coingecko:solana"]["prices"]
SER["sol_precio"] = sorted((int(p["timestamp"]), float(p["price"])) for p in sp)
def previo(s, t, dias):  # valores de los días ANTERIORES al día del cruce
    dia = t - t % 86400; ts = [x[0] for x in s]; j = bisect.bisect_left(ts, dia)
    return [s[i][1] for i in range(max(0, j - dias), j)]
def rasgos(t):
    f = {}
    for k, s in SER.items():
        v1 = previo(s, t, 1); v7 = previo(s, t, 8)
        if len(v7) >= 8 and v1:
            f[k + "_tend"] = v1[0] / (sum(v7[:7]) / 7)  # ayer / promedio de los 7 días anteriores
            if k == "pumpfun_vol": f["pumpfun_vol_nivel"] = v1[0] / 1e6
    return f
REG = [("R1 0,1M vel<=80, TP x2/-50", 0.1, 80, None, "TP x2 / piso -50 %"), ("R2 0,15M vel<=40, trailing 20 % desde x1,5/-35", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"),
       ("R3 0,5M vel<=20 ret<=30 %, TP x3/-50", 0.5, 20, .3, "TP x3 / piso -50 %")]
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
p("TEMPERATURA DEL MERCADO × 3 REGLAS (días previos al cruce; cortes fijados en C y aplicados igual a V y M; descriptivo)")
for nom, L, v, rt, en in REG:
    casos = {}
    for U, g in SS.items():
        S, res = g["S"], g["res"]
        for i, x in enumerate(S):
            if x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt):
                u = x["s"]["u"]; casos.setdefault(u, []).append((rasgos(x["s"]["ts"][x["k"]]), 20 * res(i, en)[0]))
    p(f"\n=== {nom}: " + " | ".join(f"{u} n{len(c)} {sum(r for _, r in c):+.0f}" for u, c in sorted(casos.items())))
    for k in ["pumpfun_vol_nivel", "pumpfun_vol_tend", "pumpswap_vol_tend", "dex_solana_vol_tend", "bonk_vol_tend", "sol_precio_tend"]:
        base = [f[k] for f, _ in casos.get("C", []) if k in f]
        if len(base) < 30: p(f"   {k}: sin datos suficientes en C ({len(base)})"); continue
        q = np.quantile(base, [1/3, 2/3]); lin = []
        for u in ("C", "V", "M"):
            P = [(f[k], r) for f, r in casos.get(u, []) if k in f]
            if not P: continue
            t3 = []
            for nm, lo, hi in (("bajo", -1e18, q[0]), ("medio", q[0], q[1]), ("alto", q[1], 1e18)):
                G = [r for x, r in P if lo < x <= hi]
                t3.append(f"{nm} n{len(G)} {100*sum(r > 0 for r in G)/max(1, len(G)):.0f} % {sum(G):+.0f}")
            lin.append(f"{u}: " + ", ".join(t3))
        p(f"   {k} (cortes {q[0]:.3g}/{q[1]:.3g}): " + " || ".join(lin))
open("datos/estudios/integral/solana_rango_temperatura.txt", "w").write("\n".join(O) + "\n")
