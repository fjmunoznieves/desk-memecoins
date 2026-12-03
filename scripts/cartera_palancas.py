"""Fran 3-dic 20:17 UTC: medir "sin Solana" y entrada más grande (1/4, 1/3 del capital) en las 4 carteras, con salida actual y
sombra BSC. Mismas señales de la regla W (tokens jóvenes), 100 USD iniciales, costos 6 %. DENTRO DE MUESTRA. Paper, solo estudio."""
import runpy, io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/cartera_salidas.py")
S, salida, sim, base, somb = g["S"], g["salida"], g["sim"], g["base"], g["somb"]
med = sorted(e["ts"] for e in S)[len(S) // 2]
out = []; p = out.append
p(f"Palancas sobre {len(S)} señales regla W (tokens jóvenes). Cartera desde 100 USD. Dentro de muestra.")
p("universo | salida | cartera | tomadas | saltadas | máx abiertas | caja final | sin top3 | mitad 1 (desde 100) | mitad 2 (desde 100) | capital mínimo")
def minimo(L, mx_, modo):
    L = sorted(L); caja = 100.0; ab = []; mn = 100.0
    for t_in, t_out, m in L:
        for y in [y for y in ab if y[0] <= t_in]: caja += y[1] * y[2] * 0.94; ab.remove(y)
        cap = caja + sum(y[1] for y in ab); mn = min(mn, cap); tam = 20 if modo == "fijo" else max(20, cap / modo)
        if len(ab) >= mx_ or caja < tam: continue
        caja -= tam; ab.append((t_out, tam, m))
    return mn
CART = [("1/5 máx 8", 8, 5), ("1/5 máx 10", 10, 5), ("20 fijo máx 8", 8, "fijo"), ("20 fijo máx 10", 10, "fijo"), ("1/4 máx 8", 8, 4), ("1/3 máx 8", 8, 3)]
for uni, filt in (("todas las cadenas", lambda e: True), ("sin Solana", lambda e: e["cad"] != "solana")):
    for sal, Z in (("actual", base), ("sombra BSC", somb)):
        idx = [i for i, e in enumerate(S) if filt(e)]
        top3 = set(sorted(idx, key=lambda i: -Z[i][2])[:3])
        for lab, mx_, modo in CART:
            L = [Z[i] for i in idx]; t, s, mx, c = sim(L, mx_, modo)
            c3 = sim([Z[i] for i in idx if i not in top3], mx_, modo)[3]
            h1 = sim([Z[i] for i in idx if S[i]["ts"] < med], mx_, modo)[3]; h2 = sim([Z[i] for i in idx if S[i]["ts"] >= med], mx_, modo)[3]
            p(f"{uni} | {sal} | {lab} | {t} | {s} | {mx} | {c:.0f} | {c3:.0f} | {h1:.0f} | {h2:.0f} | {minimo(L, mx_, modo):.0f}")
open("datos/estudios/integral/cartera_palancas_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
