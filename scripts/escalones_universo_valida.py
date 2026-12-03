"""Integral 3-dic (15): ¿los factores de 'sostener' (hallados en la sombra, velas 1 min) se repiten en tokens que NO se usaron para
encontrarlos? Universo del escaneo con velas GT 15 min (10 d). Mismas definiciones adaptadas a velas de 15 min: llegada rápida (min desde
el escalón anterior), vela de llegada %, retroceso dentro del tramo %, mechas de venta (3 velas) %, vela previa verde. Corte = mediana
DENTRO de cada escalón de 10k (así no mezcla tamaños). Se compara % sostiene lado bueno vs lado malo por zona y por mitad de fechas."""
import runpy, io, contextlib, statistics as st, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/escalones_an.py")
corte = g["corte"]
A = [a for a in g["A"] if a["fuente"] == "universo 15 min" and a["sube"] is not None]
for a in A:
    v = a["v"]; i = a["i"]; t = a["t"]
    tramo = [c for c in v[:i + 1] if a["vel"] is not None and c[0] > t - a["vel"] * 60 - 1]
    a["vela_llegada"] = (v[i][4] / v[i][1] - 1) * 100 if v[i][1] else None
    a["retroceso"] = (min(c[3] for c in tramo) / max(c[2] for c in tramo) - 1) * 100 if tramo and max(c[2] for c in tramo) else None
    w = v[max(0, i - 2):i + 1]
    a["mecha_sup"] = st.mean([(c[2] - max(c[1], c[4])) / c[4] * 100 for c in w if c[4]]) if w else None
    a["previa_verde"] = (1 if v[i - 1][4] > v[i - 1][1] else 0) if i else None
F = [("Llegada rápida", "vel", "bajo"), ("Vela de llegada grande", "vela_llegada", "alto"), ("Poco retroceso en el tramo", "retroceso", "alto"),
     ("Pocas mechas de venta", "mecha_sup", "bajo"), ("Vela previa verde", "previa_verde", "alto")]
for _, k, lado in F:          # lado bueno por escalón (mediana dentro del escalón)
    por = collections.defaultdict(list)
    for a in A:
        if a[k] is not None: por[a["L"]].append(a)
    for L, S in por.items():
        med = st.median(a[k] for a in S)
        for a in S:
            if k == "previa_verde": a["b_" + k] = a[k] == 1
            else: a["b_" + k] = (a[k] > med) if lado == "alto" else (a[k] < med)
pc = lambda S: sum(a["sube"] for a in S) / len(S) * 100 if S else float("nan")
out = []; p = out.append
p(f"Universo 15 min: {len(A)} llegadas con desenlace, {len({a['tok'] for a in A})} tokens (ninguno está en la sombra donde se hallaron los factores)")
for lo, hi, lab in ((10000, 100000, "10-100k"), (100000, 300000, "100-300k"), (300000, 1000000, "300k-1M"), (1000000, 3000000, "1M-3M"), (3000000, 1e13, "3M+")):
    Z = [a for a in A if lo <= a["L"] < hi]
    if len(Z) < 100: continue
    z1 = [a for a in Z if a["ts"] < corte]; z2 = [a for a in Z if a["ts"] >= corte]
    p(f"\n=== {lab}: {len(Z)} llegadas, {len({a['tok'] for a in Z})} tokens | base sostiene {pc(Z):.0f} % (m1 {pc(z1):.0f} / m2 {pc(z2):.0f})")
    for nom, k, _ in F:
        X = [a for a in Z if ("b_" + k) in a]
        b = [a for a in X if a["b_" + k]]; m = [a for a in X if not a["b_" + k]]
        b1 = [a for a in b if a["ts"] < corte]; b2 = [a for a in b if a["ts"] >= corte]
        m1 = [a for a in m if a["ts"] < corte]; m2 = [a for a in m if a["ts"] >= corte]
        ok = pc(b1) > pc(m1) + 3 and pc(b2) > pc(m2) + 3
        inv = pc(b1) < pc(m1) - 3 and pc(b2) < pc(m2) - 3
        p(f"  {nom:28s} | bueno {pc(b):3.0f} % vs malo {pc(m):3.0f} % | m1 {pc(b1):3.0f} vs {pc(m1):3.0f} | m2 {pc(b2):3.0f} vs {pc(m2):3.0f} | {'SE REPITE' if ok else 'AL REVÉS' if inv else 'no separa'}")
open("datos/estudios/integral/escalones_universo_valida_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
