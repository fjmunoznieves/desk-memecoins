"""Integral 3-dic (13): QUÉ COMPORTAMIENTOS SOSTIENEN UN TOKEN EN SU ESCALÓN DE MC (estudio descriptivo, pedido de Fran; no es regla de
entrada/salida). Para cada llegada a un escalón de 10k (escalones_an.py) se mide lo que pasó en el tramo desde el escalón anterior hasta
la llegada, y en los minutos previos, y se compara SOSTIENE (llega al siguiente antes de volver al anterior) contra CAE.
Velas GT 1 min de la sombra (24 h); en los pools que la escucha siguió, también compradores/vendedores/billeteras nuevas/compra neta
(filas 'min'). Grupos de MC: 20-100k, 100-300k, 300k-1M, 1M-3M. Factor positivo = tercil con más 'sostiene' que la base en las DOS mitades."""
import runpy, io, contextlib, gzip, json, glob, csv, collections, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/escalones_an.py")
A = [a for a in g["A"] if a["fuente"] == "sombra 1 min" and a["sube"] is not None and a["vel"] is not None]
corte = g["corte"]; PASO = g["PASO"]
POOL = {}
for f in glob.glob("datos/estudios/noentramos/velas_*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        d = json.loads(l); POOL[d["tok"]] = d.get("pool")
MIN = collections.defaultdict(dict)
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] != "min": continue
        try:
            kv = dict(x.split("=") for x in r["firma"].split(";"))
            MIN[r["clave"]][int(float(r["recv_ts"]) // 60) - 1] = (int(kv["nc"]), int(kv["nv"]), int(kv.get("nuevos", 0)), float(r["sol"] or 0) - float(kv.get("sv", 0)))
        except Exception: continue
for a in A:
    v = a["v"]; i = a["i"]; t = a["t"]
    tramo = [c for c in v[:i + 1] if c[0] > t - a["vel"] * 60 - 1]          # desde el escalón anterior hasta la llegada
    w15 = [c for c in v[:i + 1] if c[0] > t - 900]
    a["vol_tramo_rel"] = sum(c[5] for c in tramo) / a["L"] * 100            # volumen del tramo / MC del escalón (%)
    a["vol5_rel"] = a["vol5"] / a["L"] * 100
    a["acel"] = a["vol5"] / (a["vol15"] / 3) if a["vol15"] else None       # volumen 5 min vs promedio de 15 min (>1 acelera)
    a["retroceso"] = (min(c[3] for c in tramo) / max(c[2] for c in tramo) - 1) * 100 if tramo else None   # caída máx dentro del tramo
    a["minutos_activos"] = sum(1 for c in tramo if c[5] > 0) / max(len(tramo), 1)
    a["mecha_sup"] = st.mean([(c[2] - max(c[1], c[4])) / c[4] * 100 for c in v[max(0, i - 4):i + 1]])   # mechas de venta arriba, 5 velas
    a["vela_llegada"] = (v[i][4] / v[i][1] - 1) * 100                         # tamaño de la vela que llega
    m = MIN.get(POOL.get(a["tok"]), {}); m0 = int(t // 60)
    win = [m.get(m0 - k) for k in range(0, 5)]; win = [x for x in win if x]
    a["nc5"] = sum(x[0] for x in win) if m else None; a["nv5"] = sum(x[1] for x in win) if m else None
    a["nuevos5"] = sum(x[2] for x in win) if m else None; a["neto5"] = sum(x[3] for x in win) if m else None
    a["pct_compra5"] = (a["nc5"] / (a["nc5"] + a["nv5"])) if m and (a["nc5"] + a["nv5"]) else None
FEAT = [("Minutos desde el escalón anterior", "vel"), ("Volumen del tramo / MC (%)", "vol_tramo_rel"), ("Volumen 5 min / MC (%)", "vol5_rel"),
        ("Aceleración volumen (5 min vs 15 min)", "acel"), ("Velas verdes últimos 10 min", "verdes"), ("Retroceso máx dentro del tramo (%)", "retroceso"),
        ("Minutos con operaciones en el tramo", "minutos_activos"), ("Mechas de venta arriba (5 velas, %)", "mecha_sup"), ("Vela de llegada (%)", "vela_llegada"),
        ("Compradores 5 min (escucha)", "nc5"), ("Vendedores 5 min (escucha)", "nv5"), ("Billeteras nuevas 5 min (escucha)", "nuevos5"),
        ("Compra neta SOL 5 min (escucha)", "neto5"), ("% compradores sobre total 5 min (escucha)", "pct_compra5")]
out = []; p = lambda *x: out.append(" ".join(str(y) for y in x))
GR = [(20000, 100000, "20-100k"), (100000, 300000, "100-300k"), (300000, 1000000, "300k-1M"), (1000000, 3000000, "1M-3M")]
RES = {}
for lo, hi, lab in GR:
    L = [a for a in A if lo <= a["L"] < hi]
    M1 = [a for a in L if a["ts"] < corte]; M2 = [a for a in L if a["ts"] >= corte]
    b = sum(a["sube"] for a in L) / len(L) * 100; b1 = sum(a["sube"] for a in M1) / len(M1) * 100; b2 = sum(a["sube"] for a in M2) / len(M2) * 100
    p(f"\n=== Escalones {lab}: {len(L)} llegadas de {len({a['tok'] for a in L})} tokens | sostiene {b:.0f} % (m1 {b1:.0f} / m2 {b2:.0f})")
    p("  Comportamiento | mediana sostienen | mediana caen | tercil bajo / medio / alto: % sostiene (m1/m2) | lectura")
    for nom, k in FEAT:
        X = sorted(a[k] for a in L if a[k] is not None)
        if len(X) < 60: p(f"  {nom}: pocos datos ({len(X)})"); continue
        si = [a[k] for a in L if a[k] is not None and a["sube"]]; no = [a[k] for a in L if a[k] is not None and not a["sube"]]
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        cel = []; tasas = []
        for c in (lambda x: x < q1, lambda x: q1 <= x < q2, lambda x: x >= q2):
            S = [a for a in L if a[k] is not None and c(a[k])]
            s1 = [a for a in S if a["ts"] < corte]; s2 = [a for a in S if a["ts"] >= corte]
            r1 = sum(a["sube"] for a in s1) / len(s1) * 100 if s1 else float("nan"); r2 = sum(a["sube"] for a in s2) / len(s2) * 100 if s2 else float("nan")
            cel.append(f"{sum(a['sube'] for a in S)/len(S)*100:3.0f} % ({r1:3.0f}/{r2:3.0f}, n {len(S)})" if S else "-"); tasas.append((r1, r2))
        lect = []
        for j, nm in ((0, f"bajo (<{q1:.3g})"), (2, f"alto (>={q2:.3g})")):
            r1, r2 = tasas[j]
            if r1 > b1 + 3 and r2 > b2 + 3: lect.append(f"POSITIVO {nm}")
            elif r1 < b1 - 3 and r2 < b2 - 3: lect.append(f"NEGATIVO {nm}")
        p(f"  {nom:42s} | {st.median(si):9.3g} | {st.median(no):9.3g} | {' / '.join(cel)} | {', '.join(lect) or 'no separa'}")
open("datos/estudios/integral/escalones_factores_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
