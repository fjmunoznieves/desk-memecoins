"""Fran 3-dic 19:52 UTC: "¿cómo no perder el x11 de 抄底?" Salidas alternativas sobre las MISMAS entradas de la regla W congelada
(población tokens jóvenes, sel2 de regla_W_historial.py). Solo cambia la salida; la entrada y el piso -35 % antes del x2 no cambian.
Velas GT 1 min, decisión por CIERRE, llenado realista = min(cierre, apertura siguiente). Horizonte = las velas disponibles (~24 h):
lo que sigue abierto se cierra al último cierre. Costos 6 %. Paper, solo estudio; ninguna variante se activa sin OK de Fran."""
import runpy, io, contextlib, collections, datetime as dt
import numpy as np
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/regla_W_historial.py")
S, tope = g["sel2"], g["tope"]
usd = lambda m: 20 * m * 0.94 - 20

def salida(v, ent, p, tramos, trail=None, be=False):
    """tramos: lista de (multiplicador objetivo, fracción a vender). El resto (si queda) sale por trail (% desde el máximo de cierre)
    activado tras el primer objetivo, o a break-even si be=True (stop en la entrada tras el primer objetivo). Piso -35 % mientras
    no se toque el primer objetivo. Devuelve (t_in, t_out, multiplicador ponderado)."""
    rest, acum, k, mx, armado = 1.0, 0.0, 0, p, False
    for j in range(ent + 1, len(v)):
        c = v[j][4]; nx = v[j + 1][1] if j + 1 < len(v) else c; fill = min(c, nx) / p
        mx = max(mx, c)
        if not armado and c < 0.65 * p: return v[ent][0], v[j][0], acum + rest * fill
        while k < len(tramos) and c >= tramos[k][0] * p and rest > 1e-9:
            q = min(tramos[k][1], rest); acum += q * fill; rest -= q; k += 1; armado = True
        if rest <= 1e-9: return v[ent][0], v[j][0], acum
        if armado:
            stop = 0.0
            if trail: stop = max(stop, mx * (1 - trail))
            if be: stop = max(stop, p)
            if stop and c < stop: return v[ent][0], v[j][0], acum + rest * fill
    return v[ent][0], v[-1][0], acum + rest * v[-1][4] / p

V = [("BASE actual: todo en x2", dict(tramos=[(2, 1)])),
     ("Mitad en x2, resto trail 30 %", dict(tramos=[(2, .5)], trail=.30)),
     ("Mitad en x2, resto trail 50 %", dict(tramos=[(2, .5)], trail=.50)),
     ("Mitad en x2, resto stop en la entrada", dict(tramos=[(2, .5)], be=True)),
     ("Mitad en x2, resto a 24 h (sin stop)", dict(tramos=[(2, .5)])),
     ("Tercios: x2, x4, resto trail 50 %", dict(tramos=[(2, 1/3), (4, 1/3)], trail=.50)),
     ("Todo con trail 50 % tras tocar x2", dict(tramos=[(2, 0)], trail=.50)),
     ("Recuperar inversión en x2 (52 %), resto trail 50 %", dict(tramos=[(2, .532)], trail=.50))]
med = np.median([e["ts"] for e in S])
out = []; pr = out.append
pr(f"Salidas alternativas sobre las {len(S)} entradas de la regla W (tokens jóvenes, {dt.datetime.fromtimestamp(min(e['ts'] for e in S), dt.UTC):%d-%b} a {dt.datetime.fromtimestamp(max(e['ts'] for e in S), dt.UTC):%d-%b}). 20 USD por entrada, costos 6 %, llenado realista.")
pr("variante | total USD | sin top3 | mitad 1 | mitad 2 | Solana | BSC | Robinhood | tope 100 (caja final) | mejor caso")
for lab, kw in V:
    R = []
    for e in S:
        t0, t1, m = salida(e["v"], e["ent"], e["p"], **kw); R.append((e, t0, t1, m, usd(m)))
    u = sorted((r[4] for r in R), reverse=True)
    f = lambda c: sum(r[4] for r in R if c(r[0]))
    top = max(R, key=lambda r: r[3])
    pr(f"{lab} | {sum(u):+.0f} | {sum(u[3:]):+.0f} | {f(lambda e: e['ts'] < med):+.0f} | {f(lambda e: e['ts'] >= med):+.0f} | "
       f"{f(lambda e: e['cad']=='solana'):+.0f} | {f(lambda e: e['cad']=='bsc'):+.0f} | {f(lambda e: e['cad']=='robinhood'):+.0f} | "
       f"{100 + tope([(r[1], r[2], r[4]) for r in R])[0]:.0f} | {top[0]['sym']} x{top[3]:.1f}")
open("datos/estudios/integral/salidas_W_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
# Combinación por cadena (criterio: BSC deja correr, el resto se queda con la base). Elegida mirando la tabla de arriba → dentro de muestra.
pr2 = []
for trail in (.30, .50):
    R = []
    for e in S:
        kw = dict(tramos=[(2, .5)], trail=trail) if e["cad"] == "bsc" else dict(tramos=[(2, 1)])
        t0, t1, m = salida(e["v"], e["ent"], e["p"], **kw); R.append((e, t0, t1, m, usd(m)))
    u = sorted((r[4] for r in R), reverse=True)
    b = sorted((r[4] for r in R if r[0]["cad"] == "bsc"), reverse=True)
    f = lambda c: sum(r[4] for r in R if c(r[0]))
    pr2.append(f"BSC mitad en x2 + trail {trail*100:.0f} %, resto base | {sum(u):+.0f} | sin top3 {sum(u[3:]):+.0f} | mitad 1 {f(lambda e: e['ts'] < med):+.0f} | mitad 2 {f(lambda e: e['ts'] >= med):+.0f} | "
               f"BSC n {len(b)} {sum(b):+.0f}, BSC sin top3 {sum(b[3:]):+.0f} | tope 100 caja {100 + tope([(r[1], r[2], r[4]) for r in R])[0]:.0f}")
bb = sorted((usd(salida(e["v"], e["ent"], e["p"], tramos=[(2, 1)])[2]) for e in S if e["cad"] == "bsc"), reverse=True)
pr2.append(f"(referencia BSC con la base: n {len(bb)} {sum(bb):+.0f}, sin top3 {sum(bb[3:]):+.0f})")
open("datos/estudios/integral/salidas_W_3dic.txt", "a").write("\n".join(pr2) + "\n")
print("\n".join(pr2))
