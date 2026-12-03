"""Integral 3-dic (26): del ciclo de los ~500 (ciclo_multiplicadores.py) sale el patrón: suben en VARIOS impulsos (mediana 3; 4-7 a MC alto)
separados por retrocesos de ~25 % (el más hondo ~ -48 %), mientras que los que no multiplican hacen 1 impulso y mueren.
Regla que lo usa sin mirar el futuro (zigzag en vivo, giro de 15 %):
  ENTRADA cuando el cierre supera el máximo del impulso anterior después de un retroceso confirmado (>= 15 %): "segundo impulso".
          (variante: tercer impulso). Compra al cierre de la vela siguiente.
  SALIDA  por estructura: vende si el cierre rompe el último mínimo confirmado (deja de hacer mínimos más altos);
          variante: ese mínimo o -X % desde el máximo, lo que pase primero. Venta realista. Fin 24 h.
Mide: % que ya multiplicó / sigue x1,5 desde la entrada, dinero, sin top3, mitades, tope 100 por mitad. Paper."""
import runpy, io, contextlib, statistics as st, itertools
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/ciclo_multiplicadores.py")
TT = g["TT"]; corte = g["corte"]; Z = 0.15
usd = lambda m: 20 * m * 0.94 - 20
def marcas(e):
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    return sum([c1 is not None and c1 >= 107, liq is not None and liq < 21, mc is not None and mc >= 175000, c5 is not None and c5 < 0, bs5 is not None and bs5 < 1.4])
def correr(e, nimp, xstop, tp=0):
    v = [c for c in e["v"] if c[0] >= e["t0"]][1:]
    if len(v) < 10 or not v[0][4]: return None
    d = 0; ext = 0; highs = []; lows = []; imp = 0; pos = None
    for i in range(1, len(v)):
        c = v[i][4]
        if pos is None:
            if d >= 0 and c > v[ext][4]: ext = i if d == 1 or d == 0 else ext
            if d == 0:
                if c >= v[0][4] * (1 + Z): d = 1; ext = i
                elif c <= v[0][4] * (1 - Z): d = -1; ext = i
                continue
            if d == 1:
                if c > v[ext][4]: ext = i
                elif c <= v[ext][4] * (1 - Z): highs.append(v[ext][4]); d = -1; ext = i
            else:
                if c < v[ext][4]: ext = i
                elif c >= v[ext][4] * (1 + Z): lows.append(v[ext][4]); d = 1; ext = i
            # ruptura del máximo del impulso anterior tras un retroceso confirmado
            if highs and lows and d == 1 and c > highs[-1]:
                imp += 1; highs[-1] = float("inf")          # contar una vez por ruptura
                if imp >= nimp - 1 and i + 1 < len(v):
                    pos = dict(i=i + 1, p=v[i + 1][4], low=lows[-1], mx=v[i + 1][4], j0=i + 1)
            continue
        if i <= pos["i"]: continue
        pos["mx"] = max(pos["mx"], c)
        # actualizar mínimo estructural: retrocesos confirmados después de entrar
        if c <= pos["mx"] * (1 - Z): pos.setdefault("enret", True); pos["fondo"] = min(pos.get("fondo", c), c)
        if pos.get("enret") and c >= pos["fondo"] * (1 + Z): pos["low"] = max(pos["low"], pos["fondo"]); pos.pop("enret"); pos.pop("fondo")
        if tp and c >= pos["p"] * tp:
            return dict(t_in=v[pos["i"]][0], t_out=v[i][0], m=c / pos["p"], techo=max(x[4] for x in v[pos["i"]:]) / pos["p"], mc_in=None)
        if c < pos["low"] or (xstop and c < pos["mx"] * (1 - xstop)):
            nx = v[i + 1][1] if i + 1 < len(v) else c
            return dict(t_in=v[pos["i"]][0], t_out=v[i][0], m=min(c, nx) / pos["p"], techo=max(x[4] for x in v[pos["i"]:]) / pos["p"],
                        mc_in=e["mc"] * pos["p"] / e["p0"] if e["p0"] else None)
    if pos: return dict(t_in=v[pos["i"]][0], t_out=v[-1][0], m=v[-1][4] / pos["p"], techo=max(x[4] for x in v[pos["i"]:]) / pos["p"], mc_in=None)
    return None
def tope(L):
    caja = 100.0; ab = []; tom = []
    for x in sorted(L, key=lambda y: y["t_in"]):
        for y in [y for y in ab if y[0] <= x["t_in"]]: caja += 20 + y[1]; ab.remove(y)
        if len(ab) >= 5 or caja < 20: continue
        caja -= 20; ab.append((x["t_out"], usd(x["m"]))); tom.append(usd(x["m"]))
    return sum(tom), len(tom)
out = []; p = out.append
S = [e for e in TT if e["cob"] >= 20 or not e["viva"]]
p(f"Series completas: {len(S)}. Entrada en ruptura del impulso anterior (zigzag 15 % en vivo). 20 USD, 6 %, venta realista.")
p("Entrada | salida | filtro | n | sigue x1,5 desde la entrada % | vendió mediana | USD | sin top3 | m1 / m2 | gana % | tope 100 m1 / m2")
for nimp, xs, filtro, tp in itertools.product((2, 3), (0, 0.3), (0, 1), (0, 1.5, 2)):
    R = []
    for e in S:
        if marcas(e) < filtro: continue
        x = correr(e, nimp, xs, tp)
        if x: x["e"] = e; R.append(x)
    if len(R) < 20: continue
    s = sorted((usd(x["m"]) for x in R), reverse=True)
    r1 = [x for x in R if x["e"]["ts"] < corte]; r2 = [x for x in R if x["e"]["ts"] >= corte]
    p(f"  {'2.º' if nimp == 2 else '3.er'} impulso | {'mín. estructural' + (f' o -{int(xs*100)} %' if xs else '') + (f' + TP x{tp}' if tp else ''):34s} | {'1+ señal perfil' if filtro else 'todos':15s} | {len(R):4d} | {sum(x['techo'] >= 1.5 for x in R)/len(R)*100:3.0f} % | {st.median(x['m'] for x in R):.2f}x | {sum(s):+6.0f} | {sum(s[3:]):+6.0f} | {sum(usd(x['m']) for x in r1):+5.0f} / {sum(usd(x['m']) for x in r2):+5.0f} | {sum(u > 0 for u in s)/len(s)*100:3.0f} % | {tope(r1)[0]:+5.0f} / {tope(r2)[0]:+5.0f}")
open("datos/estudios/integral/estructura_impulsos_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
