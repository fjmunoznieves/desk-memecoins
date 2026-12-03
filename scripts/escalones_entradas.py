"""Integral 3-dic (16), pedido de Fran 12:54 UTC: ¿aplicar los escalones a los tokens ya detectados da más utilidad, y combinados con
las señales que ya tenemos (perfil al verlos) encuentran mejores entradas? Muestra: sombra 1.610 (velas GT 1 min 24 h, completas).
ENTRADA: primera llegada del token a un escalón de 10k dentro del rango, opcionalmente solo si la llegada tiene POCAS MECHAS DE VENTA
(único factor que se repitió fuera de muestra; corte = mediana de m1 por zona) y/o si al verlo cumplía la señal de perfil.
Compra al cierre de la vela siguiente a la llegada. SALIDA por escalones: vende cuando el cierre cae k escalones bajo el más alto
alcanzado (k=1,2,3; sobre 300k el escalón se agranda como en escalones_an), al peor entre ese cierre y la apertura siguiente (realista);
o fin de las 24 h. Capital: tope 100 USD POR MITAD (cada mitad arranca con 100; si no, una mitad quebrada deja la otra en 0), 20 por entrada, máx 5 abiertas, 1 por token, 6 % costos. Combinaciones elegidas en m1 y
juzgadas en m2; se informa cuántas se probaron. Paper, solo estudio."""
import runpy, io, contextlib, statistics as st, itertools
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/escalones_an.py")
corte = g["corte"]; PASO = g["PASO"]; esc = g["esc"]
INFO = {e["tok"]: e for e in g["T"]}
A = [a for a in g["A"] if a["fuente"] == "sombra 1 min"]
for a in A:
    v = a["v"]; i = a["i"]
    a["mecha"] = st.mean([(c[2] - max(c[1], c[4])) / c[4] * 100 for c in v[max(0, i - 4):i + 1] if c[4]])
ZON = lambda L: 0 if L < 100000 else 1 if L < 300000 else 2 if L < 1000000 else 3
THR = {z: st.median([a["mecha"] for a in A if ZON(a["L"]) == z and a["ts"] < corte]) for z in range(4)}
def perfil(e, cual):
    if cual == "ninguno": return True
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    marcas = [c1 is not None and c1 >= 107, liq is not None and liq < 21, mc is not None and mc >= 175000, c5 is not None and c5 < 0, bs5 is not None and bs5 < 1.4]
    if cual == "c1>=107": return marcas[0]
    if cual == "2+ de 5": return sum(marcas) >= 2
    if cual == "3+ de 5": return sum(marcas) >= 3
def salida(a, k):
    v = a["v"]; i = a["i"] + 1
    if i >= len(v) or not a["p"]: return None
    p_in = v[i][4]; f = a["L"] / a["p"]; mx = a["L"]
    for j in range(i + 1, len(v)):
        mc = v[j][4] * f; mx = max(mx, esc(mc))
        if mc < mx - k * PASO * max(1, mx // 100000 if mx >= 300000 else 1):
            nx = v[j + 1][1] if j + 1 < len(v) else v[j][4]
            return v[i][0], v[j][0], min(v[j][4], nx) / p_in
    return v[i][0], v[-1][0], v[-1][4] / p_in
usd = lambda m: 20 * m * 0.94 - 20
def tope(R):
    caja = 100.0; abiertas = []; tom = []; salt = 0
    for t_in, t_out, u, a in sorted(R, key=lambda x: x[0]):
        for x in [x for x in abiertas if x[0] <= t_in]: caja += 20 + x[1]; abiertas.remove(x)
        if len(abiertas) >= 5 or caja < 20: salt += 1; continue
        caja -= 20; abiertas.append((t_out, u)); tom.append((u, a))
    return tom, salt
RANGOS = [(20000, 100000), (100000, 300000), (300000, 1000000), (20000, 1000000)]
out = []; p = out.append
p(f"Muestra sombra 1 min: {len({a['tok'] for a in A})} tokens, {len(A)} llegadas. Corte de mechas (mediana m1) por zona: " + ", ".join(f"{['<100k','100-300k','300k-1M','1M+'][z]} {THR[z]:.2f} %" for z in range(4)))
p("Columnas: n tomadas con tope (saltadas) | USD con tope (m1+m2) | sin top3 | m1 / m2 con tope | gana % | SIN TOPE: USD (n), promedio por entrada, gana %, m1 / m2")
filas = []
for (lo, hi), mech, pf, k in itertools.product(RANGOS, (False, True), ("ninguno", "c1>=107", "2+ de 5", "3+ de 5"), (1, 2, 3)):
    E = {}
    for a in sorted(A, key=lambda a: (a["tok"], a["t"])):
        if a["tok"] in E or not lo <= a["L"] < hi: continue
        e = INFO.get(a["tok"])
        if not e or not perfil(e, pf): continue
        if mech and a["mecha"] >= THR[ZON(a["L"])]: continue
        E[a["tok"]] = a
    R = []
    for a in E.values():
        s = salida(a, k)
        if s: R.append((s[0], s[1], usd(s[2]), a))
    if len(R) < 15: continue
    t1, s1 = tope([r for r in R if r[3]["ts"] < corte]); t2, s2 = tope([r for r in R if r[3]["ts"] >= corte])   # cada mitad con su caja de 100
    tom = t1 + t2; salt = s1 + s2
    s = sorted((u for u, a in tom), reverse=True)
    m1 = sum(u for u, a in t1); m2 = sum(u for u, a in t2)
    n1 = len(t1)
    lab = f"{lo/1e3:.0f}-{hi/1e3:.0f}k | mechas {'pocas' if mech else 'todas'} | perfil {pf:8s} | sale a {k} escalón(es)"
    filas.append(dict(lab=lab, n=len(tom), salt=salt, tot=sum(s), sin3=sum(s[3:]), m1=m1, m2=m2, n1=n1, gana=sum(u > 0 for u, a in tom) / len(tom) * 100,
                      sintope=sum(u for _, _, u, _ in R), nR=len(R), prom=st.mean(u for _, _, u, _ in R), ganaR=sum(u > 0 for _, _, u, _ in R) / len(R) * 100,
                      sp1=sum(u for _, _, u, a in R if a["ts"] < corte), sp2=sum(u for _, _, u, a in R if a["ts"] >= corte), mech=mech, pf=pf, rango=(lo, hi), k=k))
p(f"\nCombinaciones probadas: {len(filas)} (con >= 15 entradas). Por azar, alguna saldrá positiva; vale lo que es positivo en m1 Y m2 Y sin top3.")
p("\n1) BASES (sin mechas ni perfil), salida a 1/2/3 escalones:")
for f in filas:
    if not f["mech"] and f["pf"] == "ninguno": p(f"   {f['lab']} | n {f['n']:3d} ({f['salt']}) | {f['tot']:+6.0f} | sin top3 {f['sin3']:+6.0f} | m1 {f['m1']:+5.0f} / m2 {f['m2']:+5.0f} | gana {f['gana']:3.0f} % | sin tope {f['sintope']:+6.0f} ({f['nR']}) prom {f['prom']:+5.1f} gana {f['ganaR']:3.0f} % m1 {f['sp1']:+5.0f} / m2 {f['sp2']:+5.0f}")
p("\n2) ¿Pocas mechas mejora a la base? (mismo rango, perfil ninguno)")
for f in filas:
    if f["mech"] and f["pf"] == "ninguno": p(f"   {f['lab']} | n {f['n']:3d} ({f['salt']}) | {f['tot']:+6.0f} | sin top3 {f['sin3']:+6.0f} | m1 {f['m1']:+5.0f} / m2 {f['m2']:+5.0f} | gana {f['gana']:3.0f} % | sin tope {f['sintope']:+6.0f} ({f['nR']}) prom {f['prom']:+5.1f} gana {f['ganaR']:3.0f} % m1 {f['sp1']:+5.0f} / m2 {f['sp2']:+5.0f}")
p("\n3) Mejores 10 elegidas por m1 -> cómo les fue en m2 (fuera de muestra)")
for f in sorted(filas, key=lambda f: -f["m1"])[:10]:
    p(f"   {f['lab']} | n {f['n']:3d} | m1 {f['m1']:+5.0f} -> m2 {f['m2']:+5.0f} | total {f['tot']:+6.0f} | sin top3 {f['sin3']:+6.0f} | gana {f['gana']:3.0f} % | sin tope {f['sintope']:+6.0f} ({f['nR']}) prom {f['prom']:+5.1f}")
p("\n3b) Mejores 10 por promedio por entrada SIN TOPE en m1 -> m2")
for f in sorted(filas, key=lambda f: -f["sp1"] / max(1, f["nR"]))[:10]:
    p(f"   {f['lab']} | n {f['nR']:3d} | sin tope m1 {f['sp1']:+6.0f} -> m2 {f['sp2']:+6.0f} | prom {f['prom']:+5.1f} | gana {f['ganaR']:3.0f} %")
rob = [f for f in filas if f["m1"] > 0 and f["m2"] > 0 and f["sin3"] > 0]
p(f"\n4) Positivas en m1, m2 y sin top3: {len(rob)} de {len(filas)}")
for f in sorted(rob, key=lambda f: -f["sin3"]):
    p(f"   {f['lab']} | n {f['n']:3d} ({f['salt']}) | {f['tot']:+6.0f} | sin top3 {f['sin3']:+6.0f} | m1 {f['m1']:+5.0f} / m2 {f['m2']:+5.0f} | gana {f['gana']:3.0f} %")
open("datos/estudios/integral/escalones_entradas_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
