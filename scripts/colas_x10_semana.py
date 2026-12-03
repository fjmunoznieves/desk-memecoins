"""Integral 3-dic (31), Fran 14:48 UTC: ¿la plata está en pocos x10+ y se repiten cada semana? Cuenta x2/x5/x10+ por CIERRE
(x10 sostenido = al menos 3 velas cerradas >= x10, para no contar velas sueltas raras) desde la entrada (cierre del minuto siguiente
a verlo), por semana y cadena, en la sombra (1.610) y en los tokens nuevos del universo. Luego salidas fijadas de antemano que dejan
correr (sin optimizar): A piso -35 % y, tras x2, trail 50 %; B mitad en x2 + resto trail 50 %; C TP x2 piso -35 % (referencia).
Llenado realista (peor entre cierre y apertura siguiente). Resultado por semana, sin el mejor de CADA semana, sin top3 y con tope 100.
Paper, solo estudio."""
import runpy, io, contextlib, collections, datetime as dt
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    gs = runpy.run_path("scripts/perfil_an.py"); gn = runpy.run_path("scripts/puntaje_validacion_2927.py")
usd = lambda m: 20 * m * 0.94 - 20
tope = gn["tope"]
P = []
for e in gs["T"]:
    P.append(dict(src="sombra", tok=e["tok"], sym=e["sym"], cad=e["cad"], ts=e["ts"], v=e["v"], p=e["p0"], liq_mc=e["liq_mc"], c1=e["c1"], mc=e["mc"]))
for i, n in enumerate(gn["mc_ok"]):
    P.append(dict(src="nuevo" + ("_comp" if i in set(gn["comp"]) else ""), tok=n["tok"], sym=n["sym"], cad=n["cad"], ts=n["ts"], v=n["v"], p=n["v"][0][4],
                  liq_mc=n["x"]["liq_mc"], c1=n["x"]["c1"], mc=n["x"]["mc"]))
def mult(x):
    cl = sorted((c[4] / x["p"] for c in x["v"][1:]), reverse=True)
    return cl[2] if len(cl) >= 3 else 0   # 3.ª mejor vela cerrada = nivel sostenido
def salida(v, p, modo):
    mx = p; mitad = None; arm = False
    for j in range(1, len(v)):
        c = v[j][4]; mx = max(mx, c); nx = v[j + 1][1] if j + 1 < len(v) else c; f = min(c, nx) / p
        if modo == "C":
            if c >= 2 * p: return v[0][0], v[j][0], f
            if c < 0.65 * p: return v[0][0], v[j][0], f
        else:
            if mitad is None and modo == "B" and c >= 2 * p: mitad = f; continue
            if mx >= 2 * p: arm = True
            if (arm and c < 0.5 * mx) or (not arm and c < 0.65 * p):
                return v[0][0], v[j][0], ((mitad + f) / 2 if mitad else f)
    fin = v[-1][4] / p
    return v[0][0], v[-1][0], ((mitad + fin) / 2 if mitad else fin)
sem = lambda ts: dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%G-S%V")
out = []; pr = out.append
pr("¿Los x10+ se repiten cada semana? Entrada = cierre del minuto siguiente a verlo; múltiplos por CIERRE sostenido (3.ª mejor vela), 24 h.")
GR = [("sombra todas", lambda x: x["src"] == "sombra"), ("sombra solana", lambda x: x["src"] == "sombra" and x["cad"] == "solana"),
      ("nuevos comparables todas", lambda x: x["src"] == "nuevo_comp"), ("nuevos comparables solana", lambda x: x["src"] == "nuevo_comp" and x["cad"] == "solana"),
      ("nuevos todos", lambda x: x["src"].startswith("nuevo"))]
for lab, f in GR:
    L = [x for x in P if f(x)]
    for x in L: x["m"] = mult(x)
    pr(f"\n== {lab}: n {len(L)} | x2 {sum(x['m']>=2 for x in L)} ({sum(x['m']>=2 for x in L)/len(L)*100:.0f} %) | x5 {sum(x['m']>=5 for x in L)} | x10 {sum(x['m']>=10 for x in L)} ==")
    W = collections.defaultdict(list)
    for x in L: W[sem(x["ts"])].append(x)
    pr("  semana | n | x2 | x5 | x10 | USD salida A (deja correr) | sin el mejor de la semana | B (mitad x2) | C (TP x2)")
    tot = collections.Counter()
    for w in sorted(W):
        X = W[w]; r = {}
        for mo in "ABC":
            u = sorted((usd(salida(x["v"], x["p"], mo)[2]) for x in X), reverse=True); r[mo] = u
        pr(f"  {w} | {len(X):4d} | {sum(x['m']>=2 for x in X):3d} | {sum(x['m']>=5 for x in X):3d} | {sum(x['m']>=10 for x in X):3d} | {sum(r['A']):+7.0f} | {sum(r['A'][1:]):+7.0f} | {sum(r['B']):+7.0f} | {sum(r['C']):+7.0f}")
    for mo in "ABC":
        R = [(x, salida(x["v"], x["p"], mo)) for x in L]; u = sorted((usd(z[2]) for _, z in R), reverse=True)
        top = sorted(R, key=lambda t: -t[1][2])[:3]
        pr(f"  Total salida {mo}: {sum(u):+.0f} | sin top3 {sum(u[3:]):+.0f} | tope100 {tope([(z[0], z[1], usd(z[2])) for _, z in R])[0]:+.0f} | por entrada {sum(u)/len(u):+.2f} | top3: " +
           ", ".join(f"{x['sym']} x{z[2]:.1f}" for x, z in top))
open("datos/estudios/integral/colas_x10_semana_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
