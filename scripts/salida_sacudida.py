"""Integral 3-dic (24): SALIDA QUE AGUANTA SACUDIDAS (reglas de sacudida_vs_caida.py, cortes de m1):
Cuando el cierre cae 20 % desde el máximo (ya sobre +10 % de la entrada):
  - vende YA si la caída es de caída real: tardó < 3 min, o la peor vela fue < -18 %, o el volumen/min de la caída >= 1,75x el de la subida;
  - si no, espera 5 min (confirmación): aguanta si recuperó >= 28 % de la caída; vende si recuperó < 4,5 %; en medio, variante A vende / B aguanta.
  - siempre: vende si cae a 0,5x del máximo (piso) o, antes de +10 %, stop a 0,5x de la entrada.
Venta realista (peor entre cierre y apertura siguiente; si espera, al cierre del minuto 5). Se compara con trail 20/30 % simple.
Mide: lo capturado de los que multiplicaron (x1,5), lo que cuestan los demás, neto, sin top3, mitades. Paper."""
import runpy, io, contextlib, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/multiplicadores_captura.py")
S = [e for e in g["TT"] if e["cob"] >= 20 or not e["viva"]]; corte = g["corte"]; usd = g["usd"]
def marcas(e):
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    return sum([c1 is not None and c1 >= 107, liq is not None and liq < 21, mc is not None and mc >= 175000, c5 is not None and c5 < 0, bs5 is not None and bs5 < 1.4])
def vende(v, j): nx = v[j + 1][1] if j + 1 < len(v) else v[j][4]; return min(v[j][4], nx)
def sim(e, modo):
    v = [c for c in e["v"] if c[0] >= e["t0"]]
    if len(v) < 3 or not v[1][4]: return None
    p_in = v[1][4]; techo = max(c[4] for c in v[1:]) / p_in; mx = p_in; jmx = 1; espera = None
    for j in range(2, len(v)):
        c = v[j]
        if c[4] > mx: mx = c[4]; jmx = j; espera = None; continue
        if mx < 1.1 * p_in:
            if c[4] <= 0.5 * p_in: return techo, vende(v, j) / p_in
            continue
        if c[4] <= 0.5 * mx: return techo, vende(v, j) / p_in
        if modo.startswith("trail"):
            if c[4] < mx * (1 - int(modo[5:]) / 100): return techo, vende(v, j) / p_in
            continue
        if espera is not None:
            if j >= espera[0] + 5:
                rec = (c[4] - espera[1]) / (mx - espera[1]) if mx > espera[1] else 0
                if rec >= 0.28 or (modo == "B" and rec >= 0.045): espera = (10 ** 9, 0); continue    # aguanta hasta nuevo máximo
                return techo, c[4] / p_in
            continue
        if c[4] <= mx * 0.8:
            caida = v[jmx:j + 1]; sub = v[max(1, jmx - 30):jmx + 1]; dur = max(j - jmx, 1)
            peor = min((x[4] / x[1] - 1) * 100 for x in caida[1:] if x[1]) if any(x[1] for x in caida[1:]) else 0
            vr = (sum(x[5] for x in caida) / dur) / max(sum(x[5] for x in sub) / max(len(sub), 1), 1e-9)
            if dur < 3 or peor < -18.4 or vr >= 1.75: return techo, vende(v, j) / p_in
            espera = (j, c[4])
    return techo, v[-1][4] / p_in
out = []; p = out.append
p("Salida que aguanta sacudidas vs trail simple. Series completas. Entrada al minuto siguiente de verlos. 20 USD, 6 %.")
p("Salida | filtro | multiplicaron x1,5 n | % vendidos >= +50 % | vendió mediana / techo | USD multiplicaron | USD demás | neto | sin top3 | m1 / m2")
for modo in ("trail20", "trail30", "A", "B"):
    for filtro in (0, 1, 2, 3):
        R = [(e, y) for e in S if marcas(e) >= filtro and (y := sim(e, modo))]
        W = [(e, y) for e, y in R if y[0] >= 1.5]; L = [(e, y) for e, y in R if y[0] < 1.5]
        uw = sum(usd(y[1]) for e, y in W); ul = sum(usd(y[1]) for e, y in L); s = sorted((usd(y[1]) for e, y in R), reverse=True)
        m1 = sum(usd(y[1]) for e, y in R if e["ts"] < corte); m2 = sum(usd(y[1]) for e, y in R if e["ts"] >= corte)
        nom = {"A": "aguanta sacudida (dudosa vende)", "B": "aguanta sacudida (dudosa aguanta)"}.get(modo, modo.replace("trail", "trail ") + " %")
        p(f"  {nom:34s} | {(f'con {filtro}+ señales de perfil' if filtro else 'todos (BASE sin filtro)'):26s} | {len(W):3d} | {sum(y[1] >= 1.5 for e, y in W)/len(W)*100:3.0f} % | {st.median(y[1] for e, y in W):.2f}x / {st.median(y[0] for e, y in W):.2f}x | {uw:+6.0f} | {ul:+6.0f} ({len(L)}) | {uw+ul:+6.0f} | {sum(s[3:]):+6.0f} | {m1:+5.0f} / {m2:+5.0f}")
open("datos/estudios/integral/salida_sacudida_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
