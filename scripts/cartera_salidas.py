"""Fran 3-dic 20:09 UTC: las carteras del estudio (100 USD iniciales) con la salida actual (todo en x2) y con la salida sombra BSC
(BSC: mitad en x2 + trail 30 %; el resto igual). Mismas entradas de la regla W (tokens jóvenes). Paper, solo estudio."""
import runpy, io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/salidas_W.py")
S, salida = g["S"], g["salida"]
def sim(L, maxab, modo):
    L = sorted(L); caja = 100.0; ab = []; tom = salt = mx = 0
    for t_in, t_out, m in L:
        for y in [y for y in ab if y[0] <= t_in]: caja += y[1] * y[2] * 0.94; ab.remove(y)
        cap = caja + sum(y[1] for y in ab); tam = 20 if modo == "fijo" else max(20, cap / modo)
        if len(ab) >= maxab or caja < tam: salt += 1; continue
        caja -= tam; ab.append((t_out, tam, m)); tom += 1; mx = max(mx, len(ab))
    return tom, salt, mx, caja + sum(y[1] * y[2] * 0.94 for y in ab)
base = [salida(e["v"], e["ent"], e["p"], tramos=[(2, 1)]) for e in S]
somb = [salida(e["v"], e["ent"], e["p"], tramos=[(2, .5)], trail=.30) if e["cad"] == "bsc" else b for e, b in zip(S, base)]
top3 = sorted(range(len(S)), key=lambda i: -base[i][2])[:3]
top3s = sorted(range(len(S)), key=lambda i: -somb[i][2])[:3]
out = []; p = out.append
p(f"{len(S)} señales regla W (tokens jóvenes), cartera desde 100 USD, costos 6 %. Salida actual vs sombra BSC.")
p("cartera | tomadas | saltadas | máx abiertas | caja final actual | caja final sombra BSC | sin top3 actual | sin top3 sombra")
for lab, mx_, modo in (("Estudio: 20 fijo, máx 5", 5, "fijo"), ("20 fijo según caja (máx 10)", 10, "fijo"), ("1/5 del capital, máx 5", 5, 5),
                       ("EN VIVO 1/5 del capital, máx 8", 8, 5), ("EN VIVO 1/5 del capital, máx 10", 10, 5),
                       ("EN VIVO 20 fijo, máx 8", 8, "fijo"), ("EN VIVO 20 fijo, máx 10", 10, "fijo")):
    a = sim(base, mx_, modo); b = sim(somb, mx_, modo)
    a3 = sim([x for i, x in enumerate(base) if i not in top3], mx_, modo)[3]; b3 = sim([x for i, x in enumerate(somb) if i not in top3s], mx_, modo)[3]
    p(f"{lab} | {a[0]} | {a[1]} | {a[2]} | {a[3]:.0f} | {b[3]:.0f} | {a3:.0f} | {b3:.0f}")
open("datos/estudios/integral/cartera_salidas_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
