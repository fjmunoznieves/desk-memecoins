"""Fran 3-dic 15:26 UTC: medir reinvirtiendo utilidades. Entrada = 1/5 del capital total (mínimo 20 USD); se pueden abrir más
entradas mientras haya caja, hasta un máximo de 8 o de 10 abiertas. También 5 fijas de 20 y "más cupos de 20" como referencia.
Sobre la regla W congelada con tokens jóvenes (regla_W_historial.py). Por mitades de fecha y sin top3. Paper, solo estudio."""
import runpy, io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/regla_W_historial.py")
SEL = g["sel2"]
def sim(L, maxab, modo):
    L = sorted((e["z"][0], e["z"][1], e["z"][2], e["tok"]) for e in L)
    caja = 100.0; ab = []; tom = salt = mx = 0; minimo = 100.0
    for t_in, t_out, m, tok in L:
        for y in [y for y in ab if y[0] <= t_in]: caja += y[1] * y[2] * 0.94; ab.remove(y)
        cap = caja + sum(y[1] for y in ab); minimo = min(minimo, cap)
        tam = 20 if modo == "fijo" else max(20, cap / modo)
        if len(ab) >= maxab or caja < tam: salt += 1; continue
        caja -= tam; ab.append((t_out, tam, m)); tom += 1; mx = max(mx, len(ab))
    for y in ab: caja += y[1] * y[2] * 0.94
    return tom, salt, mx, caja, minimo
out = []; p = out.append
corte = sorted(e["ts"] for e in SEL)[len(SEL) // 2]
top3 = {e["tok"] for e in sorted(SEL, key=lambda e: -e["u"])[:3]}
p("Cartera reinvirtiendo, regla W tokens jóvenes (136 señales, 15-nov a 3-dic). Empieza con 100 USD. Costos 6 %.")
p("Variante | tomadas | saltadas | máx abiertas | capital mínimo | caja final | sin top3 | mitad 1 (desde 100) | mitad 2 (desde 100)")
for lab, maxab, modo in (("5 fijas de 20", 5, "fijo"), ("cupos de 20 según caja (máx 10)", 10, "fijo"), ("1/5 del capital, máx 5", 5, 5),
                         ("1/8 del capital, máx 8", 8, 8), ("1/10 del capital, máx 10", 10, 10)):
    t, s, mx, c, mn = sim(SEL, maxab, modo)
    c3 = sim([e for e in SEL if e["tok"] not in top3], maxab, modo)[3]
    h1 = sim([e for e in SEL if e["ts"] < corte], maxab, modo)[3]; h2 = sim([e for e in SEL if e["ts"] >= corte], maxab, modo)[3]
    p(f"  {lab:32s} | {t:3d} | {s:3d} | {mx:2d} | {mn:6.0f} | {c:7.0f} | {c3:6.0f} | {h1:6.0f} | {h2:6.0f}")
open("datos/estudios/integral/cartera_reinversion_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
