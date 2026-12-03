"""Integral 3-dic (21), Fran 13:37 UTC: el objetivo son los ~500 de los 1.610 que multiplicaron. ¿Cuántos atrapa la medición y con cuánto?
Multiplicó = cierre >= x2 sobre el precio al verlo dentro de las 24 h (también x1,5 y x3). Entrada = cierre del minuto siguiente a verlo.
Salida = señal de techo de techo_ajuste (escalones +20 %, llegada con 2+ señales de debilidad o cierre 2 escalones bajo el máximo),
venta realista (peor entre cierre y apertura siguiente). Se separa: lo que dejan los que multiplicaron vs lo que cuestan los demás."""
import runpy, io, contextlib, statistics as st, math
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/ruta_pct.py")
T_all = runpy.run_path  # placeholder
gg = g["g"]; TT = [e for e in gg["T"] if not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
corte = g["corte"]; zona = g["zona"]
r = 1.20; lr = math.log(r)
usd = lambda m: 20 * m * 0.94 - 20
def sim(e, s_deb=2, q=2, MED=None):
    v = [c for c in e["v"] if c[0] >= e["t0"]]
    if len(v) < 3: return None
    f = e["mc"] / e["p0"]; i = 1; p_in = v[i][4]
    if not p_in: return None
    pico = max(c[4] for c in v[i:]) / p_in
    top = -1; last = None
    for jj in range(i + 1, len(v)):
        c = v[jj]; mc = c[4] * f
        if mc >= 20000:
            k = int(math.log(mc / 20000) / lr)
            if k > top:
                # llegada a escalón nuevo: medir debilidad vs tramo anterior
                i0 = last["i"] if last else max(0, jj - 30); tr = v[i0:jj + 1]; mins = max((c[0] - v[i0][0]) / 60, 1)
                a = dict(i=jj, mins=mins, volmin=sum(x[5] for x in tr) / mins, verdes=sum(x[4] > x[1] for x in tr) / len(tr) * 100, vela=(c[4] / c[1] - 1) * 100 if c[1] else 0)
                if last and top >= 0:
                    sen = (mins / last["mins"] > 1) + (a["volmin"] < last["volmin"]) + (a["vela"] < 6) + (a["verdes"] < last["verdes"])
                    if sen >= s_deb and k > (int(math.log(e["mc"] / 20000) / lr) if e["mc"] >= 20000 else -1):
                        nx = v[jj + 1][1] if jj + 1 < len(v) else c[4]; return pico, min(c[4], nx) / p_in, "debilidad"
                last = a; top = k
            if top >= 0 and mc < 20000 * r ** (top - q):
                nx = v[jj + 1][1] if jj + 1 < len(v) else c[4]; return pico, min(c[4], nx) / p_in, "cae"
    return pico, v[-1][4] / p_in, "fin"
out = []; p = out.append
completos = [e for e in TT if e["cob"] >= 20 or not e["viva"]]
for nom, S in (("TODOS los medidos (incluye series cortas)", TT), ("Series completas (>= 20 h o muertos)", completos)):
    R = [(e, x) for e in S if (x := sim(e))]
    p(f"\n=== {nom}: {len(R)} tokens")
    for umb in (1.5, 2, 3):
        W = [(e, x) for e, x in R if x[0] >= umb]; L = [(e, x) for e, x in R if x[0] < umb]
        uw = [usd(x[1]) for e, x in W]; ul = [usd(x[1]) for e, x in L]
        cap = [x[1] / x[0] * 100 for e, x in W]
        atrap = sum(1 for e, x in W if x[1] >= 1.5) / len(W) * 100 if W else 0
        p(f"  Multiplicó x{umb}: {len(W)} ({len(W)/len(R)*100:.0f} %) | de ellos salieron con >= +50 %: {atrap:.0f} % | mediana vendió a {st.median(x[1] for e, x in W):.2f}x (techo mediano {st.median(x[0] for e, x in W):.2f}x, captura {st.median(cap):.0f} % del techo)")
        p(f"     dinero: los que multiplicaron {sum(uw):+.0f} USD | los demás {len(L)} cuestan {sum(ul):+.0f} USD (mediana {st.median(ul):+.1f}) | neto {sum(uw)+sum(ul):+.0f}")
    W2 = sorted([(e, x) for e, x in R if x[0] >= 2], key=lambda y: -y[1][1])
    sal = {}
    for e, x in W2: sal[x[2]] = sal.get(x[2], 0) + 1
    p(f"  Cómo salieron los x2: {sal}. Los 10 que más dejaron:")
    for e, x in W2[:10]:
        p(f"     {e.get('sym')} {e['cad']} {e['tok']} techo x{x[0]:.1f} vendió x{x[1]:.2f} ({x[2]})")
    m1 = [usd(x[1]) for e, x in R if e["ts"] < corte]; m2 = [usd(x[1]) for e, x in R if e["ts"] >= corte]
    s = sorted((usd(x[1]) for e, x in R), reverse=True)
    p(f"  TOTAL todos (entrar a todos al verlos, esta salida): {sum(s):+.0f} | sin top3 {sum(s[3:]):+.0f} | m1 {sum(m1):+.0f} m2 {sum(m2):+.0f}")
open("datos/estudios/integral/multiplicadores_captura_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
