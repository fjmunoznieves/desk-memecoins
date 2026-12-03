"""Integral 3-dic (17), pedido de Fran 13:09 UTC: RUTA DE CADA TOKEN escalón por escalón hasta su máximo (sombra 1.610, velas GT 1 min
24 h, ya sabemos qué pasó). Para cada token se registra cada escalón al que llegó (primera vez, por cierre) y cómo venía en ese tramo
(desde el escalón anterior): minutos, volumen por minuto / MC, retroceso, mechas de venta, % velas verdes, vela de llegada; y el CAMBIO
contra su propio tramo anterior (¿se está debilitando?). Se marca a cuántos escalones estaba del máximo que alcanzó.
Pregunta: ¿el máximo se anunció en el mismo escalón o desde el anterior por caída del comportamiento?
Escalones: 10k hasta 300k, 50k hasta 1M, 250k hasta 3M, 1M arriba (para que un escalón sea un movimiento real, >= 3-5 %).
Salidas: tabla resumen (ruta_escalones_3dic.txt) y una fila por token y escalón (ruta_escalones_tokens.tsv). Paper, solo estudio."""
import runpy, io, contextlib, statistics as st, csv, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
T = [e for e in g["T"] if (e["cob"] >= 20 or not e["viva"]) and e["mc"] and not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
def paso(mc): return 10000 if mc < 300000 else 50000 if mc < 1000000 else 250000 if mc < 3000000 else 1000000
def esc(mc): s = paso(mc); return int(mc // s) * s
def sig(L): return L + paso(L)
corte = sorted(e["ts"] for e in T)[len(T) // 2]
R = []
for e in T:
    v = [c for c in e["v"] if c[0] >= e["t0"]]
    if len(v) < 5: continue
    mcs = [e["mc"] * c[4] / e["p0"] for c in v]
    vistos = {}; arr = []
    for i, c in enumerate(v):
        L = esc(mcs[i])
        if L < 20000 or L in vistos: continue
        if arr and L < arr[-1]["L"]: vistos[L] = i; continue          # solo llegadas a escalones NUEVOS más altos (la ruta de subida)
        vistos[L] = i
        i0 = arr[-1]["i"] if arr else max(0, i - 30)
        tr = v[i0:i + 1]; mins = max((c[0] - v[i0][0]) / 60, 1)
        a = dict(tok=e["tok"], sym=e.get("sym"), cad=e["cad"], ts=e["ts"], L=L, i=i, t=c[0],
                 mins=mins, volmin=sum(x[5] for x in tr) / mins / L * 1e4,                      # USD por minuto por cada 10k de MC
                 retro=(min(x[3] for x in tr) / max(x[2] for x in tr) - 1) * 100,
                 mecha=st.mean([(x[2] - max(x[1], x[4])) / x[4] * 100 for x in v[max(0, i - 4):i + 1] if x[4]]),
                 verdes=sum(x[4] > x[1] for x in tr) / len(tr) * 100,
                 vela=(c[4] / c[1] - 1) * 100 if c[1] else 0)
        if arr:
            p = arr[-1]
            a["d_vol"] = a["volmin"] / p["volmin"] if p["volmin"] else None
            a["d_mins"] = a["mins"] / p["mins"]
            a["d_mecha"] = a["mecha"] - p["mecha"]; a["d_verdes"] = a["verdes"] - p["verdes"]
        arr.append(a)
    if len(arr) < 2: continue
    pico = max(a["L"] for a in arr); n = len(arr)
    post_min = min(mcs[arr[-1]["i"]:]) if arr else None
    for k, a in enumerate(arr):
        a["dist"] = n - 1 - k                         # escalones nuevos que todavía le faltaban por alcanzar
        a["pico"] = pico; a["n_esc"] = n
        a["caida_post"] = (post_min / (a["L"]) - 1) * 100 if a["dist"] == 0 else None
    R += arr[1:]                                      # la primera llegada no tiene tramo anterior comparable
out = []; p = out.append
toks = {a["tok"] for a in R}
p(f"Ruta de subida: {len(toks)} tokens con 2+ escalones nuevos, {len(R)} llegadas con tramo anterior. Corte de mitades {corte}.")
p("dist = cuántos escalones NUEVOS le faltaban por alcanzar. dist 0 = llegó a su máximo; 1 = le faltaba uno; 3+ = todavía le quedaba recorrido.")
F = [("Minutos del tramo", "mins"), ("Vol/min por 10k MC (USD)", "volmin"), ("Retroceso en el tramo %", "retro"), ("Mechas de venta %", "mecha"),
     ("Velas verdes del tramo %", "verdes"), ("Vela de llegada %", "vela"), ("Vol/min vs tramo anterior (x)", "d_vol"),
     ("Minutos vs tramo anterior (x)", "d_mins"), ("Mechas vs tramo anterior (pts)", "d_mecha"), ("Verdes vs tramo anterior (pts)", "d_verdes")]
ZON = [(20000, 100000, "20-100k"), (100000, 300000, "100-300k"), (300000, 1000000, "300k-1M"), (1000000, 1e13, "1M+")]
DG = [("máximo (0)", lambda d: d == 0), ("1 antes", lambda d: d == 1), ("2 antes", lambda d: d == 2), ("3+ antes", lambda d: d >= 3)]
for lo, hi, lab in ZON:
    Z = [a for a in R if lo <= a["L"] < hi]
    if len(Z) < 50: continue
    p(f"\n=== {lab}: {len(Z)} llegadas de {len({a['tok'] for a in Z})} tokens | " + " | ".join(f"{n} {sum(1 for a in Z if c(a['dist']))}" for n, c in DG))
    p("  Medianas por distancia al máximo:      " + " | ".join(f"{n:>11s}" for n, _ in DG) + " | ¿se mueve igual en m1 y m2?")
    for nom, k in F:
        fila = []; m12 = []
        for n, c in DG:
            X = [a[k] for a in Z if c(a["dist"]) and a.get(k) is not None]
            fila.append(f"{st.median(X):11.3g}" if len(X) >= 10 else f"{'-':>11s}")
        for half in (lambda a: a["ts"] < corte, lambda a: a["ts"] >= corte):
            x0 = [a[k] for a in Z if a["dist"] == 0 and half(a) and a.get(k) is not None]; x3 = [a[k] for a in Z if a["dist"] >= 3 and half(a) and a.get(k) is not None]
            m12.append((st.median(x0) - st.median(x3)) if len(x0) >= 10 and len(x3) >= 10 else None)
        cons = "sí" if None not in m12 and (m12[0] > 0) == (m12[1] > 0) and abs(m12[0]) > 0 and abs(m12[1]) > 0 else "no"
        p(f"  {nom:36s} " + " | ".join(fila) + f" | {cons} (máx−3+: m1 {m12[0] if m12[0] is None else round(m12[0], 3)}, m2 {m12[1] if m12[1] is None else round(m12[1], 3)})")
# AVISO: ¿se puede reconocer, al llegar a un escalón, que el máximo está en este o el siguiente? Señales de debilitamiento elegidas en m1.
p("\n=== AVISO DE MÁXIMO: al llegar a un escalón, ¿las señales de debilitamiento dicen que el máximo es este o el siguiente (dist 0-1)?")
p("   Cortes = terciles de m1 en cada zona. 'acierta' = de las llegadas con aviso, % que estaban a 0-1 del máximo; 'base' = % sin aviso.")
p("   'cubre' = de los máximos reales (dist 0), % que tuvieron aviso en su llegada o en la anterior.")
SEN = [("vol/min cae (d_vol bajo)", "d_vol", "bajo"), ("tramo más lento (d_mins alto)", "d_mins", "alto"), ("más mechas (d_mecha alto)", "d_mecha", "alto"),
       ("menos verdes (d_verdes bajo)", "d_verdes", "bajo"), ("retroceso hondo (retro bajo)", "retro", "bajo"), ("vol/min bajo", "volmin", "bajo")]
for lo, hi, lab in ZON:
    Z = [a for a in R if lo <= a["L"] < hi]
    if len(Z) < 100: continue
    p(f"  -- {lab}")
    for nom, k, lado in SEN:
        X1 = sorted(a[k] for a in Z if a["ts"] < corte and a.get(k) is not None)
        if len(X1) < 30: continue
        q = X1[len(X1) // 3] if lado == "bajo" else X1[2 * len(X1) // 3]
        av = (lambda a, k=k, q=q: a.get(k) is not None and (a[k] < q if lado == "bajo" else a[k] >= q))
        res = []
        for half in (lambda a: a["ts"] < corte, lambda a: a["ts"] >= corte):
            H = [a for a in Z if half(a) and a.get(k) is not None]
            si = [a for a in H if av(a)]; no = [a for a in H if not av(a)]
            ac = sum(a["dist"] <= 1 for a in si) / len(si) * 100 if si else float("nan")
            ba = sum(a["dist"] <= 1 for a in no) / len(no) * 100 if no else float("nan")
            res.append((ac, ba, len(si)))
        picos = [a for a in Z if a["dist"] == 0]
        prev = {(a["tok"], a["dist"]): a for a in R}
        cub = sum(1 for a in picos if av(a) or (prev.get((a["tok"], 1)) and av(prev[(a["tok"], 1)]))) / max(len(picos), 1) * 100
        ok = all(r[0] > r[1] + 5 for r in res)
        p(f"     {nom:32s} corte {q:8.3g} | m1 acierta {res[0][0]:3.0f} % vs base {res[0][1]:3.0f} % (n {res[0][2]}) | m2 {res[1][0]:3.0f} % vs {res[1][1]:3.0f} % (n {res[1][2]}) | cubre {cub:3.0f} % de los máximos | {'AVISA' if ok else 'no avisa'}")
with open("datos/estudios/integral/ruta_escalones_tokens.tsv", "w", newline="") as f:
    w = csv.writer(f, delimiter="\t")
    cols = ["tok", "sym", "cad", "ts", "L", "pico", "n_esc", "dist", "mins", "volmin", "retro", "mecha", "verdes", "vela", "d_vol", "d_mins", "d_mecha", "d_verdes", "caida_post"]
    w.writerow(cols)
    for a in sorted(R, key=lambda a: (a["tok"], a["L"])): w.writerow([a.get(c) if not isinstance(a.get(c), float) else round(a[c], 4) for c in cols])
open("datos/estudios/integral/ruta_escalones_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
# AVISO COMBINADO: cuántas señales de debilitamiento a la vez (tramo más lento, vol/min cae, vela de llegada más chica, menos verdes),
# cortes = mediana de m1 por zona. ¿Con 3-4 señales a la vez acierta más que la base en las dos mitades?
p("\n=== AVISO COMBINADO (señales a la vez: tramo más lento que el anterior, vol/min cae, vela de llegada chica, menos verdes; cortes = mediana m1)")
for lo, hi, lab in ZON:
    Z = [a for a in R if lo <= a["L"] < hi and a.get("d_vol") is not None]
    if len(Z) < 100: continue
    Z1 = [a for a in Z if a["ts"] < corte]
    md = {k: st.median(a[k] for a in Z1) for k in ("d_mins", "d_vol", "vela", "d_verdes")}
    for a in Z: a["nsen"] = (a["d_mins"] > md["d_mins"]) + (a["d_vol"] < md["d_vol"]) + (a["vela"] < md["vela"]) + (a["d_verdes"] < md["d_verdes"])
    fila = []
    for s in range(5):
        r = []
        for half in (lambda a: a["ts"] < corte, lambda a: a["ts"] >= corte):
            S = [a for a in Z if half(a) and a["nsen"] == s]
            r.append(f"{sum(a['dist'] <= 1 for a in S) / len(S) * 100:3.0f} % (n {len(S)})" if S else "-")
        fila.append(f"{s} señales: m1 {r[0]} m2 {r[1]}")
    base = sum(a["dist"] <= 1 for a in Z) / len(Z) * 100
    p(f"  {lab} (base {base:.0f} % están a 0-1 del máximo): " + " | ".join(fila))
open("datos/estudios/integral/ruta_escalones_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out[-6:]))
