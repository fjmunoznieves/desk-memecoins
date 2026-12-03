"""Integral 3-dic (22): la salida por debilidad vendía a los que multiplicaron demasiado pronto (mediana 1,18x con techo 2,17x).
Rejilla de salidas medida sobre los ~500 que multiplicaron x1,5 (objetivo de Fran) y sobre el costo en los demás. Entrada = minuto
siguiente a verlos. Filtro de entrada opcional: descartar los que no tienen ninguna de las 5 señales de perfil (6 % x2, dato 3-dic)."""
import runpy, io, contextlib, statistics as st, math, itertools
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/multiplicadores_captura.py")
TT = g["TT"]; corte = g["corte"]; usd = g["usd"]
mk = runpy.run_path("scripts/ruta_pct.py", run_name="x") if False else None
def marcas(e):
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    return sum([c1 is not None and c1 >= 107, liq is not None and liq < 21, mc is not None and mc >= 175000, c5 is not None and c5 < 0, bs5 is not None and bs5 < 1.4])
def sim(e, modo, x):
    v = [c for c in e["v"] if c[0] >= e["t0"]]
    if len(v) < 3 or not v[1][4]: return None
    p_in = v[1][4]; pico = max(c[4] for c in v[1:]) / p_in; mx = p_in; armado = False
    for jj in range(2, len(v)):
        c = v[jj]; mx = max(mx, c[4])
        if modo == "trail":                     # vende si el cierre cae x % desde el máximo cierre
            hit = c[4] < mx * (1 - x)
        elif modo == "trail_armado":            # trail x solo después de haber hecho x1,5; antes stop -50 %
            if mx >= 1.5 * p_in: armado = True
            hit = (c[4] < mx * (1 - x)) if armado else (c[4] < 0.5 * p_in)
        elif modo == "escalonado":              # trail que se aprieta: 50 % hasta x2, luego x
            hit = c[4] < mx * (1 - (0.5 if mx < 2 * p_in else x))
        if hit:
            nx = v[jj + 1][1] if jj + 1 < len(v) else c[4]
            return pico, min(c[4], nx) / p_in
    return pico, v[-1][4] / p_in
out = []; p = out.append
S = [e for e in TT if e["cob"] >= 20 or not e["viva"]]
p(f"Series completas: {len(S)} tokens. Multiplicó = techo por cierre >= x1,5 desde la entrada. Venta realista. 20 USD/entrada, 6 %.")
p("Salida | filtro | multiplicaron n | % de ellos vendidos >= +50 % | vendió mediana / techo mediano | USD de los que multiplicaron | USD de los demás | neto | sin top3 | m1 / m2")
for (modo, x), filtro in itertools.product([("trail", 0.3), ("trail", 0.4), ("trail", 0.5), ("trail_armado", 0.25), ("trail_armado", 0.35), ("escalonado", 0.25), ("escalonado", 0.35)], (False, True)):
    R = [(e, y) for e in S if (not filtro or marcas(e) >= 1) and (y := sim(e, modo, x))]
    W = [(e, y) for e, y in R if y[0] >= 1.5]; L = [(e, y) for e, y in R if y[0] < 1.5]
    uw = sum(usd(y[1]) for e, y in W); ul = sum(usd(y[1]) for e, y in L); s = sorted((usd(y[1]) for e, y in R), reverse=True)
    m1 = sum(usd(y[1]) for e, y in R if e["ts"] < corte); m2 = sum(usd(y[1]) for e, y in R if e["ts"] >= corte)
    p(f"  {modo} {int(x*100)} % | {'sin las 0 señales' if filtro else 'todos':17s} | {len(W):3d} | {sum(y[1] >= 1.5 for e, y in W)/len(W)*100:3.0f} % | {st.median(y[1] for e, y in W):.2f}x / {st.median(y[0] for e, y in W):.2f}x | {uw:+6.0f} | {ul:+6.0f} ({len(L)}) | {uw+ul:+6.0f} | {sum(s[3:]):+6.0f} | {m1:+5.0f} / {m2:+5.0f}")
open("datos/estudios/integral/multiplicadores_salidas_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
