"""Integral 3-dic (14): factores que sostienen, ESCALÓN POR ESCALÓN de 10k (pedido de Fran: sin agrupar por criterio).
Mismos datos que escalones_factores.py (sombra, velas GT 1 min). Para cada escalón: base % sostiene (m1/m2) y, para los factores más
fuertes de los grupos, % sostiene en la mitad alta vs baja del factor (corte = mediana del escalón). Se marca 'pocos' si n < 60.
Hasta 300k escalones de 10k; arriba, mismo 10k pero se listan solo los que tienen n >= 30. Descriptivo, no regla."""
import runpy, io, contextlib, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/escalones_factores.py")
A = g["A"]; corte = g["corte"]
F = [("Llegada rápida (min desde anterior)", "vel", "bajo"), ("Vela de llegada %", "vela_llegada", "alto"),
     ("Retroceso en el tramo %", "retroceso", "alto"), ("Mechas de venta %", "mecha_sup", "bajo"), ("Velas verdes 10 min", "verdes", "alto")]
pc = lambda S: sum(a["sube"] for a in S) / len(S) * 100 if S else float("nan")
out = []; p = out.append
p("Escalón | n | sostiene % (m1/m2) | " + " | ".join(f"{n}: lado bueno vs malo (m1/m2 del bueno)" for n, _, _ in F))
for L in sorted({a["L"] for a in A}):
    S = [a for a in A if a["L"] == L]
    if len(S) < 30: continue
    m1 = [a for a in S if a["ts"] < corte]; m2 = [a for a in S if a["ts"] >= corte]
    cel = []
    for _, k, lado in F:
        X = [a for a in S if a[k] is not None]
        if len(X) < 20: cel.append("-"); continue
        med = st.median(a[k] for a in X)
        hi = [a for a in X if a[k] > med]; lo = [a for a in X if a[k] <= med]
        bueno, malo = (hi, lo) if lado == "alto" else (lo, hi)
        b1 = [a for a in bueno if a["ts"] < corte]; b2 = [a for a in bueno if a["ts"] >= corte]
        mk = "*" if pc(b1) > pc(m1) and pc(b2) > pc(m2) else ""
        cel.append(f"{pc(bueno):3.0f} vs {pc(malo):3.0f} ({pc(b1):3.0f}/{pc(b2):3.0f}){mk}")
    p(f"{L/1e3:5.0f}-{(L+10000)/1e3:.0f}k | {len(S):4d}{' pocos' if len(S) < 60 else ''} | {pc(S):3.0f} ({pc(m1):3.0f}/{pc(m2):3.0f}) | " + " | ".join(cel))
p("\n* = el lado bueno supera la base del escalón en las DOS mitades. Corte del factor = mediana dentro del escalón.")
open("datos/estudios/integral/escalones_por_escalon_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
