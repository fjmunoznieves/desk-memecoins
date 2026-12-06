"""mig180 (6-dic, Fran OK 13:46 UTC "si 1 y 2 procede, pero aun asi sigue estudiando regla 1,2,3"): las 3 reglas de rango CONGELADAS
medidas en Z = muestra al azar de migraciones pump.fun en 180 días (50/día, scripts/mig180.py), sin sesgo de supervivencia, + filtros de velas.
Umbrales y salidas de las reglas NO se cambian. Filtros: corte en la mediana de la 1.ª mitad por fecha (aprende) y se mide en la 2.ª (prueba).
Cada línea: n, acierto, total 20 USD c/u, sin top3, mitades al azar (1.000), cartera 100 (5x20) y reinvirtiendo; al lado BASE sin filtro.
Salida: datos/estudios/integral/solana_rango_mig180.txt"""
import os
os.environ["UNIV"] = "Z"; os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_rango.py").read()
exec(src[src.index("import os"):src.index("CAND = []")].replace('p2(f"SOLANA', 'pass  # p2(f"SOLANA').replace('p2("Velocidad', 'pass  # p2("Velocidad'))
import time
REGLAS = [("R1 0,1M vel<=80, TP x2/piso -50", 0.1, 80, None, "TP x2 / piso -50 %"),
          ("R2 0,15M vel<=40, trail 20 % desde x1,5/piso -35", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"),
          ("R3 0,5M vel<=20 ret<=30 %, TP x3/piso -50", 0.5, 20, .3, "TP x3 / piso -50 %")]
O2 = []
def q(*z): O2.append(" ".join(str(y) for y in z)); print(*z, flush=True)
rng = random.Random(7)
def linea(I, en):
    if not I: return "n 0"
    R = [res(i, en) for i in I]; tot = sum(20 * r[0] for r in R); ac = sum(r[0] > 0 for r in R) / len(R)
    t = f"n {len(I)} | acierto {ac*100:.0f} % | {tot:+.0f} USD | sin top3 {s3(I, R)[0]:+.0f} | cartera 100 {cartera(R):+.0f} | reinv {cartera(R, True):+.0f}"
    if len(I) >= 20:
        ok = 0
        for _ in range(1000):
            idx = list(range(len(I))); rng.shuffle(idx); h = len(idx) // 2
            ok += sum(20 * R[j][0] for j in idx[:h]) > 0 and sum(20 * R[j][0] for j in idx[h:]) > 0
        t += f" | mitades ambas + {ok/10:.0f} %"
    return t
def rasgos(x):
    s, k = x["s"], x["k"]; ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]
    w60 = ts >= ts[k] - 3600; w60[k + 1:] = False; w30 = ts >= ts[k] - 1800; w30[k + 1:] = False
    v60 = vo[w60].sum(); m60 = vo[w60].mean() if w60.any() else 0
    return {"edad_h (desde migración)": (ts[k] - s["t0"]) / 3600,
            "vol 60 min / MC": v60 / (mc[k] * 1e6),
            "% velas verdes 30 min": float((c[w30] > o[w30]).mean()) if w30.any() else 0,
            "vol vela cruce / media 60 min": vo[k] / m60 if m60 else 0,
            "velocidad (min)": x["vel"], "retroceso": x["retro"]}
Z = [s for s in T if s["u"] == "Z"]
q(f"SOLANA mig180 (muestra al azar 180 días, sin sesgo) | migraciones con velas válidas {len(Z)} | cruces {len(S)} | costos {COST*100:.0f} %")
q(f"meses: {sorted(collections.Counter(time.strftime('%Y-%m', time.gmtime(s['t0'])) for s in Z).items())}")
q(f"llegan a: 0,1M {sum(s['mx']>=.1 for s in Z)} | 0,5M {sum(s['mx']>=.5 for s in Z)} | 1M {sum(s['mx']>=1 for s in Z)} | 2M {sum(s['mx']>=2 for s in Z)}")
for nom, L, v, rt, en in REGLAS:
    I = [i for i, x in enumerate(S) if x["L"] == L and x["vel"] <= v and (rt is None or x["retro"] <= rt)]
    B = [i for i, x in enumerate(S) if x["L"] == L]
    q(""); q(f"{nom}"); q(f"   REGLA: {linea(I, en)}"); q(f"   BASE sin filtro (todo cruce {L}M, misma salida): {linea(B, en)}")
    mes = collections.defaultdict(list)
    for i in I: mes[time.strftime('%Y-%m', time.gmtime(S[i]["s"]["ts"][S[i]["k"]]))].append(i)
    q("   por mes: " + " | ".join(f"{m} n{len(J)} {sum(20*res(i,en)[0] for i in J):+.0f}" for m, J in sorted(mes.items())))
    if len(I) < 20: continue
    I = sorted(I, key=lambda i: S[i]["s"]["ts"][S[i]["k"]]); h = len(I) // 2; A, Bt = I[:h], I[h:]
    F = {i: rasgos(S[i]) for i in I}
    q("   filtros de velas (corte = mediana de la 1.ª mitad por fecha; prueba = 2.ª mitad):")
    for f in F[I[0]]:
        cor = float(np.median([F[i][f] for i in A]))
        for lado, cond in (("<=", lambda z: z <= cor), (">", lambda z: z > cor)):
            a = [i for i in A if cond(F[i][f])]; b = [i for i in Bt if cond(F[i][f])]
            ra = sum(20 * res(i, en)[0] for i in a); rb = sum(20 * res(i, en)[0] for i in b)
            q(f"     {f} {lado} {cor:.3g}: aprende n{len(a)} {ra:+.0f} | prueba n{len(b)} {rb:+.0f} | todo {linea(a + b, en)}")
open("datos/estudios/integral/solana_rango_mig180.txt", "w").write("\n".join(O2) + "\n")
