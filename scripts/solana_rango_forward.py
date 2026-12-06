"""Seguimiento diario (papel) de las 3 reglas de rango CONGELADAS el 6-dic 09:30 UTC (Fran OK 09:28 UTC). NO cambiar umbrales ni salidas.
Se miden solo en M (migraciones del grabador, sin sesgo). Reporta M completo y M con cruce posterior al congelado (forward puro).
Con n>=30: total, sin top3, mitades al azar (1.000), cartera 100 (5x20) y reinvirtiendo. Salida: datos/estudios/integral/solana_rango_forward.txt"""
import os
os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # p2(f"SOLANA').replace('p2("Velocidad', 'pass  # p2("Velocidad'))
CONGELADO = 1796549400  # 2026-12-06 09:30 UTC
REGLAS = [("R1 0,1M vel<=80 min, TP x2 / piso -50 %", 0.1, 80, None, "TP x2 / piso -50 %"),
          ("R2 0,15M vel<=40 min, trailing 20 % desde x1,5 / piso -35 %", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"),
          ("R3 0,5M vel<=20 min retroceso<=30 %, TP x3 / piso -50 %", 0.5, 20, .3, "TP x3 / piso -50 %")]
O2 = []
def q(*z): O2.append(" ".join(str(y) for y in z)); print(*z, flush=True)
mad = sum(s["u"] == "M" for s in T)
q(f"SOLANA RANGO forward (reglas congeladas 6-dic 09:30 UTC) | migraciones M con velas: {mad} | costos {COST*100:.0f} %")
rng = random.Random(7)
for nom, L, v, rt, en in REGLAS:
    for etq, f in (("M todo", lambda x: True), ("M desde congelado", lambda x: x["s"]["ts"][x["k"]] >= CONGELADO)):
        I = [i for i, x in enumerate(S) if x["s"]["u"] == "M" and x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt) and f(x)]
        R = [res(i, en) for i in I]; tot = sum(20 * r[0] for r in R)
        lin = f"   {nom} | {etq}: n {len(I)} | {tot:+.0f} USD"
        if len(I) >= 30:
            ok = 0
            for _ in range(1000):
                idx = list(range(len(I))); rng.shuffle(idx); h = len(idx) // 2
                ok += sum(20 * R[j][0] for j in idx[:h]) > 0 and sum(20 * R[j][0] for j in idx[h:]) > 0
            lin += f" | sin top3 {s3(I, R)[0]:+.0f} | mitades ambas + {ok/10:.0f} % | cartera 100 {cartera(R):+.0f} | reinv {cartera(R, True):+.0f}"
        else:
            lin += " | aún pocos casos (n<30)"
        q(lin)
open("datos/estudios/integral/solana_rango_forward.txt", "w").write("\n".join(O2) + "\n")
