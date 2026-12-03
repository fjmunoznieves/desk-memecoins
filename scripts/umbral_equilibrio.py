"""Integral 3-dic (32): qué % de aciertos hace falta y si los filtros ya conocidos (con dato de estudios previos, no nuevos) lo alcanzan.
Evento W = cierra >= x2 ANTES de cerrar < -35 % desde la entrada (cierre del minuto siguiente a verlo). Salida C (TP x2 / piso -35 %,
llenado realista). Filtros fijados antes (integral-3dic): liq/MC < 48 %, c1 >= 98 %, MC >= 91k y sus combinaciones; descarte liq/MC > 138 %.
Sombra por mitades y tokens nuevos comparables como prueba fuera de muestra. Paper, solo estudio."""
import runpy, io, contextlib, itertools
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/colas_x10_semana.py")
P, salida, usd, tope = g["P"], g["salida"], g["usd"], g["tope"]
def W(x):
    for c in x["v"][1:]:
        if c[4] >= 2 * x["p"]: return True
        if c[4] < 0.65 * x["p"]: return False
    return False
F = {"liq/MC<48": lambda x: x["liq_mc"] is not None and x["liq_mc"] < 48, "c1>=98": lambda x: x["c1"] is not None and x["c1"] >= 98,
     "MC>=91k": lambda x: x["mc"] is not None and x["mc"] >= 91e3}
sombra = [x for x in P if x["src"] == "sombra"]; corte = sorted(x["ts"] for x in sombra)[len(sombra) // 2]
G = {"sombra m1": [x for x in sombra if x["ts"] < corte], "sombra m2": [x for x in sombra if x["ts"] >= corte], "nuevos comparables": [x for x in P if x["src"] == "nuevo_comp"]}
out = []; p = out.append
ga = usd(2.0); pe = usd(0.6)
p(f"Equilibrio: TP x2 gana {ga:+.1f} USD; piso -35 % con llenado realista pierde ~{pe:+.1f} (a veces más por hueco). Hace falta acertar >= {-pe/(ga-pe)*100:.0f} % (más si hay huecos).")
p("Filtro | por grupo: n, % W (x2 antes de -35 %), USD salida C, sin top3 | solo Solana")
combos = [()] + [(k,) for k in F] + list(itertools.combinations(F, 2)) + [tuple(F)]
for cb in combos:
    for desc in (False, True):
        lab = (" + ".join(cb) or "BASE sin filtro") + (" + descarte liq/MC>138" if desc else "")
        cel = []
        for gn, L in G.items():
            for cad in (None, "solana"):
                S = [x for x in L if all(F[k](x) for k in cb) and (not desc or x["liq_mc"] is None or x["liq_mc"] <= 138) and (cad is None or x["cad"] == cad)]
                if len(S) < 8: cel.append(f"{gn}{' sol' if cad else ''} n{len(S)}"); continue
                u = sorted((usd(salida(x["v"], x["p"], "C")[2]) for x in S), reverse=True)
                cel.append(f"{gn}{' sol' if cad else ''} n{len(S)} W{sum(map(W, S))/len(S)*100:.0f}% {sum(u):+.0f} (s3 {sum(u[3:]):+.0f})")
        p(f"  {lab}\n     " + " | ".join(cel))
open("datos/estudios/integral/umbral_equilibrio_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
