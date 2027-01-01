"""MIG-V con 180 días + período observado (lista de 144, ítem 76; Fran 1-ene: lo que requiere tiempo se mide con el histórico de 180 d
y el período observado, no esperando datos nuevos). Paper, solo lectura de archivos del repo. No cambia ninguna regla congelada.
Regla MIG-V tal como se propuso el 6-dic (estudio-solana-patron-a): señal en la MIGRACIÓN (k = 1.ª vela de 1 min del pool PumpSwap),
volumen de esa vela <= 5,6 % del MC (cierre x 1e9); entrada = apertura de la vela siguiente; salida TP x3 / piso -20 % en cierres de 1 min
(llenado min(cierre, apertura siguiente)), o último cierre disponible (<= ~1000 min). Costos 6 % ida y vuelta. 20 USD por entrada.
Velas limpiadas con limpia() CORREGIDA de scripts/solana_migraciones_limpio.py (la que conserva las caídas de los rugs).
Universos: Z = mig180 (muestra ~50/día de migraciones jun-dic, datos/estudios/mig180/velas_*.jsonl.gz) y
M = migraciones que vio el grabador desde 4-dic (datos/estudios/solana_migraciones/velas.jsonl.gz) = período observado.
Sin datos (sin velas o < 3 velas tras limpiar): no se sabe si daba señal -> se cuentan aparte; si se cuentan como -20 USD se dice.
Salida: datos/estudios/integral/sol_migv_180.txt"""
import gzip, json, glob, os, time, datetime as dt
import numpy as np
COST = 0.06; USD = 20; UMB = 0.056; TP = 3.0; FL = 0.8
src = open("scripts/solana_migraciones_limpio.py").read()
ns = {}; exec(src[src.index("def limpia"):src.index("def cartera")], ns)
limpia = ns["limpia"]
def cargar(pat):
    D = {}; sd = 0
    for fn in sorted(glob.glob(pat)):
        for l in gzip.open(fn, "rt"):
            try: j = json.loads(l)
            except ValueError: continue
            t = j.get("tok")
            if not t or t in D: continue
            v = limpia(j.get("v") or [])
            v = [x for x in v if x[0] >= int(j.get("mig_ts") or 0) - 60]
            if len(v) < 3: D[t] = None; sd += 1; continue
            D[t] = dict(t0=j.get("mig_ts"), ts=[x[0] for x in v], o=[x[1] for x in v], h=[x[2] for x in v], c=[x[4] for x in v], vo=[x[5] for x in v])
    return D
def sim(d, k):
    c, o, ts = d["c"], d["o"], d["ts"]
    if k + 1 >= len(c): return None
    e = o[k + 1]
    for j in range(k + 1, len(c)):
        fill = min(c[j], o[j + 1] if j + 1 < len(o) else c[j])
        if c[j] >= TP * e: return TP - 1 - COST, ts[k]
        if c[j] <= FL * e: return fill / e - 1 - COST, ts[k]
    return c[-1] / e - 1 - COST, ts[k]
def linea(nom, r):
    if not r: return f"{nom}: n 0"
    r = sorted(r, key=lambda x: x[1]); u = np.array([USD * x[0] for x in r]); h = len(u) // 2
    g = u[u > 0]; p = u[u <= 0]
    return (f"{nom}: n {len(u)} | ganan {len(g)} {g.sum():+.1f} / pierden {len(p)} {p.sum():+.1f} | neto {u.sum():+.1f} | "
            f"sin top3 {np.sort(u)[:-3].sum():+.1f} | mitades {u[:h].sum():+.1f} / {u[h:].sum():+.1f} | TP x3 {sum(x[0] >= TP - 1 - COST - 1e-9 for x in r)}")
out = [f"MIG-V (migración + vol 1.ª vela <= 5,6 % MC, TP x3 / piso -20 %, 6 % costos, 20 USD) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}",
       "Todo MEDIDO sobre velas GT de 1 min ya guardadas; sin top3 = quitando las 3 mejores; mitades por fecha de migración.", ""]
rng = np.random.default_rng(11)
for nom, pat in (("Z 180 d (mig180)", "datos/estudios/mig180/velas_*.jsonl.gz"), ("M observado (grabador desde 4-dic)", "datos/estudios/solana_migraciones/velas.jsonl.gz")):
    D = cargar(pat); ok = {t: d for t, d in D.items() if d}
    fechas = [d["t0"] for d in ok.values() if d["t0"]]
    rango = f"{dt.datetime.utcfromtimestamp(min(fechas)):%Y-%m-%d} .. {dt.datetime.utcfromtimestamp(max(fechas)):%Y-%m-%d}" if fechas else "-"
    sen, base = [], []
    for t, d in ok.items():
        k = 0; mc = d["c"][0] * 1e9
        r = sim(d, k)
        if r is None: continue
        base.append(r)
        if mc > 0 and d["vo"][0] <= UMB * mc: sen.append(r)
    out.append(f"== {nom}: {len(D)} tokens, {len(ok)} con velas válidas, {len(D) - len(ok)} sin datos | migraciones {rango}")
    out.append("   " + linea("MIG-V", sen))
    out.append("   " + linea("BASE (toda migración, misma salida)", base))
    if sen and len(base) > len(sen):
        b = np.array([USD * x[0] for x in base]); s = sum(USD * x[0] for x in sen)
        sorteos = np.array([rng.choice(b, len(sen), replace=False).sum() for _ in range(2000)])
        out.append(f"   contra azar (2.000 sorteos de {len(sen)} migraciones): {100 * np.mean(sorteos >= s):.1f} % de sorteos iguales o mejores; mediana azar {np.median(sorteos):+.1f}")
    out.append(f"   peor caso si los {len(D) - len(ok)} sin datos hubieran dado señal y valieran -20 USD: MIG-V {sum(USD * x[0] for x in sen) - 20 * (len(D) - len(ok)):+.1f} (supuesto)")
    out.append("")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/sol_migv_180.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
