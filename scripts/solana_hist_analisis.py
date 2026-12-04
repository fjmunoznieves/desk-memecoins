"""Estudio Solana historial (aparte, paper). Fran 4-dic: los que DURAN más de 20 min, ¿cuáles siguen subiendo y se sostienen? Diagnóstico integral.
Datos: datos/estudios/solana_hist/(gh/)velas_XX.jsonl.gz (velas GT 1 min desde el nacimiento: curva pump-fun + pool principal).
Vivo en D = hubo velas con volumen en [D-5, D] min de vida. Entrada = min(cierre de la 1.ª vela después de D, apertura siguiente) (realista).
Salida = regla W: TP x2 / piso −35 % por CIERRE de vela, llenado en el cierre (piso: min(cierre, apertura siguiente)); si no toca ninguno, cierre
de la última vela (≤ 1000 min de la creación del pool). Costos 6 %. 20 USD por entrada. SOSTENIDO = tocó x2 y el último cierre sigue ≥ x1,5.
Rasgos en D (solo lo sabido en D), quintiles en dos mitades (por fecha de nacimiento), modelo simple mitad 1 → mitad 2 (OOS), sin top3, cartera 100 USD."""
import json, gzip, glob, sys, os, statistics as st, collections
def cargar():
    R = {}
    for fn in glob.glob("datos/estudios/solana_hist/velas_*.jsonl.gz") + glob.glob("datos/estudios/solana_hist/gh/velas_*.jsonl.gz"):
        try:
            for l in gzip.open(fn, "rt"):
                try: r = json.loads(l); R[r["tok"]] = r
                except ValueError: pass
        except (EOFError, OSError): pass
    return list(R.values())
def serie(r):
    """une curva y pool principal: velas de la curva hasta que nace el principal, luego las del principal."""
    P = sorted([p for p in r["pools"] if p.get("v")], key=lambda p: p["creado"])
    if not P: return None, []
    t0 = P[0]["creado"]; v = list(P[0]["v"])
    for p in P[1:]:
        v = [c for c in v if c[0] < p["creado"]] + p["v"]
    v = sorted({c[0]: c for c in v if c[4] and c[4] > 0}.values())
    return t0, v
COSTO = 0.06
def medir(v, i):
    """entrada en la vela i (cierre, o apertura siguiente si es menor); recorre cierres siguientes."""
    p_in = min(v[i][4], v[i + 1][1]) if i + 1 < len(v) else v[i][4]
    for j in range(i + 1, len(v)):
        c = v[j][4]
        if c >= 2 * p_in: return "TP", 2.0 * p_in / p_in, j, p_in
        if c <= 0.65 * p_in:
            s = min(c, v[j + 1][1]) if j + 1 < len(v) else c
            return "piso", s / p_in, j, p_in
    return "abierto", v[-1][4] / p_in, len(v) - 1, p_in
filas = []
toks = cargar()
for r in toks:
    t0, v = serie(r)
    if not v: continue
    vida = (v[-1][0] - t0) / 60
    for D in (20, 30, 60, 120):
        ant = [c for c in v if c[0] - t0 <= D * 60]
        if not ant or not any(D * 60 - 300 <= c[0] - t0 <= D * 60 and c[5] > 0 for c in ant): continue
        i = len(ant)
        if i >= len(v): continue
        mot, mult, j, p_in = medir(v, i)
        sost = mot == "TP" and v[-1][4] >= 1.5 * p_in
        p0 = v[0][1] or v[0][4]; pk = max(c[2] for c in ant); pD = ant[-1][4]
        vol = lambda a, b: sum(c[5] for c in ant if a * 60 < D * 60 - (c[0] - t0) <= b * 60) if True else 0
        v5 = sum(c[5] for c in ant if D * 60 - (c[0] - t0) < 300); v15 = sum(c[5] for c in ant if 300 <= D * 60 - (c[0] - t0) < 1200)
        ult10 = [c for c in ant if D * 60 - (c[0] - t0) < 600]
        migro = any(p["dex"] != "pump-fun" and p["creado"] <= t0 + D * 60 for p in r["pools"])
        filas.append(dict(tok=r["tok"], sym=r.get("sym", "?"), t0=t0, D=D, mot=mot, mult=mult, usd=20 * (mult * (1 - COSTO) - 1), sost=sost,
                          ya_x=pD / p0 if p0 else 0, bajo_pico=(1 - pD / pk) * 100 if pk else 0, mc_usd=pD * 1e9,
                          vol5=v5, vol_acel=v5 / (v15 / 3 + 1e-9), min_activos10=len(ult10), verdes10=sum(c[4] >= c[1] for c in ult10) / (len(ult10) or 1),
                          vol_total=sum(c[5] for c in ant), migro=int(migro), min_hasta_salida=(v[j][0] - v[i][0]) / 60))
out = []; o = out.append
n_dur = {D: len({f["tok"] for f in filas if f["D"] == D}) for D in (20, 30, 60, 120)}
o(f"SOLANA HISTORIAL (estudio aparte, paper) | tokens con velas: {len(toks)} | vivos al minuto 20/30/60/120: {n_dur}")
o("Sesgo: universo = Solana que vio nuestro escaneo (18-nov → 4-dic), no toda la red. Salida regla W (TP x2 / piso −35 % por cierre, llenado realista), costos 6 %.")
RAS = (("ya_x", "ya subió (x desde nacer)"), ("bajo_pico", "% bajo su pico"), ("mc_usd", "MC USD"), ("vol5", "vol USD últimos 5 min"),
       ("vol_acel", "aceleración vol (5 min vs 15 previos)"), ("min_activos10", "min con trades de los últimos 10"), ("verdes10", "fracción velas verdes últimos 10"),
       ("vol_total", "vol USD desde nacer"))
for D in (20, 30, 60, 120):
    F = [f for f in filas if f["D"] == D]
    if len(F) < 40: o(f"\nD = {D} min: pocos ({len(F)})"); continue
    corte = st.median(f["t0"] for f in F); A = [f for f in F if f["t0"] <= corte]; B = [f for f in F if f["t0"] > corte]
    pct = lambda X, k="mot": (sum((f["mot"] == "TP") if k == "mot" else f[k] for f in X) / len(X) * 100) if X else 0
    s3 = lambda X: sum(sorted(f["usd"] for f in X)[:-3])
    o(f"\n=== D = {D} min | vivos {len(F)} | x2 antes de −35 %: {pct(F):.0f} % (mitades {pct(A):.0f}/{pct(B):.0f}) | sostenidos {pct(F,'sost'):.0f} % | "
      f"equilibrio ~33 % | BASE sin filtro {sum(f['usd'] for f in F):+.0f} USD (sin top3 {s3(F):+.0f}; mitades {sum(f['usd'] for f in A):+.0f}/{sum(f['usd'] for f in B):+.0f})")
    o(f"  migrado en D: sí {pct([f for f in F if f['migro']]):.0f} % de {sum(f['migro'] for f in F)} | no {pct([f for f in F if not f['migro']]):.0f} % de {sum(1-f['migro'] for f in F)}")
    for k, lab in RAS:
        xs = sorted(f[k] for f in F); q = [xs[int(len(xs) * i / 5)] for i in range(1, 5)]; fila = []
        for i in range(5):
            lo = q[i - 1] if i else -1e30; hi = q[i] if i < 4 else 1e30
            S = [f for f in F if lo < f[k] <= hi]
            if not S: fila.append("-"); continue
            a = [f for f in S if f["t0"] <= corte]; b = [f for f in S if f["t0"] > corte]
            fila.append(f"Q{i+1}≤{(hi if i < 4 else xs[-1]):.3g}: {pct(S):.0f} % ({pct(a):.0f}/{pct(b):.0f}) {sum(f['usd'] for f in S):+.0f}")
        o(f"  {lab}: " + " | ".join(fila))
    # modelo simple OOS: en mitad 1 elegir el mejor quintil de cada rasgo (≥ 33 % y ≥ 15 casos); en mitad 2 entrar si cumple ≥2 de esos quintiles
    reglas = []
    for k, lab in RAS:
        xs = sorted(f[k] for f in A); q = [xs[int(len(xs) * i / 5)] for i in range(1, 5)]
        for i in range(5):
            lo = q[i - 1] if i else -1e30; hi = q[i] if i < 4 else 1e30
            S = [f for f in A if lo < f[k] <= hi]
            if len(S) >= 15 and pct(S) >= 33: reglas.append((k, lo, hi, pct(S)))
    E = [f for f in B if sum(lo < f[k] <= hi for k, lo, hi, _ in reglas) >= 2]
    o(f"  OOS (quintiles ≥33 % en mitad 1: {[(k, round(p)) for k, lo, hi, p in reglas]}) → mitad 2 con ≥2: {len(E)} entradas, "
      f"x2 {pct(E):.0f} %, {sum(f['usd'] for f in E):+.0f} USD, sin top3 {s3(E):+.0f}" if reglas else "  OOS: ningún quintil ≥33 % en mitad 1")
    # cartera 100 USD, 20 por entrada, máx 5 abiertas, en orden de tiempo (BASE sin filtro)
    caja = 100.0; abiertas = []; tomadas = 0
    for f in sorted(F, key=lambda f: f["t0"] + D * 60):
        t = f["t0"] + D * 60
        for a in [a for a in abiertas if a[0] <= t]: caja += a[1]; abiertas.remove(a)
        if caja >= 20: caja -= 20; tomadas += 1; abiertas.append((t + f["min_hasta_salida"] * 60, 20 + f["usd"]))
    caja += sum(a[1] for a in abiertas)
    o(f"  cartera 100 USD (20 por entrada, BASE sin filtro): tomadas {tomadas}, final {caja:.1f} USD")
F = [f for f in filas if f["D"] == 20 and f["sost"]]
o("\nSostenidos desde el minuto 20 (x2 y siguen ≥ x1,5 al final), los de más ganancia:")
for f in sorted(F, key=lambda f: -f["usd"])[:8]:
    o(f"  {f['sym']} | solana | {f['tok']} | en min 20 ya x{f['ya_x']:.1f}, MC {f['mc_usd']:,.0f} USD, migrado {'sí' if f['migro'] else 'no'} | https://dexscreener.com/solana/{f['tok']}")
o("(Entre paréntesis: % x2 en mitad 1 / mitad 2. Una pista sirve solo si supera 33 % en ambas mitades.)")
open("datos/estudios/integral/solana_hist.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
