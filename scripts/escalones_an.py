"""Integral 3-dic (12): ESCALONES DE MC de 10k (pedido de Fran). Para cada token y cada escalón [L, L+10k) que su precio toca por CIERRE
de vela (MC = MC al verlo x precio / precio al verlo), se registra la primera llegada y qué pasó después:
  sube = llega al escalón siguiente (L+10k) antes de volver al anterior (L-10k)  -> "sostiene"
  x2   = llega a 2L antes de caer a L/2
y datos del momento de llegada (sin mirar después): minutos desde el escalón anterior (velocidad), volumen USD de los últimos 5 y 15
min, velas verdes de los últimos 10 min. Base: tokens de la sombra con velas GT 1 min (24 h, series completas, sin datos basura) y
universo con velas GT 15 min (10 d). Mitad 1 (fechas viejas) para sacar reglas; mitad 2 para probarlas. Paper, solo estudio."""
import runpy, io, contextlib, json, gzip, glob, csv, collections, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/noentramos_an.py")
T = [e for e in g["T"] if (e["cob"] >= 20 or not e["viva"]) and e["mc"] and not ((e["liq_mc"] is not None and e["liq_mc"] < 1) or (e["c1"] is not None and e["c1"] > 1e5))]
PASO = 10000
def esc(mc): return int(mc // PASO) * PASO
def llegadas(tok, ts, cad, mc0, p_ref, v, minutos_vela):
    """v = velas [t,o,h,l,c,vol] desde verlo. Devuelve lista de llegadas a escalones (primera vez por escalón)."""
    mcs = [mc0 * c[4] / p_ref for c in v]
    vistos = {}; out = []
    for i, c in enumerate(v):
        L = esc(mcs[i])
        if L < PASO or L in vistos: continue
        vistos[L] = i
        # velocidad: minutos desde la primera vez en el escalón anterior (si lo hubo)
        prev = vistos.get(L - PASO)
        vel = (c[0] - v[prev][0]) / 60 if prev is not None else None
        w5 = [x for x in v[:i + 1] if x[0] > c[0] - 300]; w15 = [x for x in v[:i + 1] if x[0] > c[0] - 900]; w10 = [x for x in v[:i + 1] if x[0] > c[0] - 600]
        sube = None; x2 = None
        for j in range(i + 1, len(v)):
            m = mcs[j]
            if sube is None:
                if m >= L + PASO: sube = True
                elif m < L - PASO: sube = False
            if x2 is None:
                if m >= 2 * L: x2 = True
                elif m <= L / 2: x2 = False
            if sube is not None and x2 is not None: break
        out.append(dict(tok=tok, ts=ts, cad=cad, L=L, i=i, t=c[0], p=c[4], vel=vel, sube=sube, x2=x2,
                        vol5=sum(x[5] for x in w5), vol15=sum(x[5] for x in w15), verdes=sum(x[4] > x[1] for x in w10) / max(len(w10), 1),
                        vela_min=minutos_vela))
    return out
A = []
for e in T: A += [dict(a, fuente="sombra 1 min", v=e["v"]) for a in llegadas(e["tok"], e["ts"], e["cad"], e["mc"], e["p0"], e["v"], 1)]
# universo 15 min (10 d): mismo cálculo
UNI = {}
for f in sorted(glob.glob("datos/estudios/universo/velas15_*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: d = json.loads(l); UNI[d["tok"]] = d
            except ValueError: pass
    except (EOFError, OSError): pass
first = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"): first.setdefault(r["token"], r)
ya = {e["tok"] for e in T}
for t, d in UNI.items():
    r = first.get(t); v0 = d["v"]; v = []
    for i, c in enumerate(v0):   # misma limpieza que universo_an: vela aislada absurda, última vela absurda, hueco absurdo
        if i and i + 1 < len(v0) and c[4] > 10 * v0[i - 1][4] and v0[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v0) and c[4] > 10 * v0[i - 1][4]: continue
        if i and i + 1 < len(v0) and c[4] < 0.1 * v0[i - 1][4] and v0[i + 1][4] > 5 * c[4]: continue
        v.append(c)
    if t in ya or not r or len(v) < 4: continue
    try: mc0 = float(r["mc"])
    except ValueError: continue
    ref = [c for c in v if c[0] <= d["ts"]]; post = [c for c in v if c[0] > d["ts"]]
    if not ref or not post or not ref[-1][1] or not 0.5 <= post[0][1] / ref[-1][1] <= 2: continue
    if max(c[4] for c in post) / ref[-1][1] > 200: continue
    A += [dict(a, fuente="universo 15 min", v=post) for a in llegadas(t, d["ts"], d["cadena"], mc0, ref[-1][1], post, 15)]
corte = sorted({a["ts"] for a in A})[len({a["ts"] for a in A}) // 2]
out = []; p = lambda *x: out.append(" ".join(str(y) for y in x))
p(f"Llegadas a escalones de 10k: {len(A)} (sombra 1 min {sum(a['fuente'] == 'sombra 1 min' for a in A)}, universo 15 min {sum(a['fuente'] == 'universo 15 min' for a in A)}) | tokens {len({a['tok'] for a in A})}")
p("\n1) POR ESCALÓN: de los que llegaron, cuántos sostienen (llegan al siguiente antes de volver al anterior) y cuántos hacen x2 antes de -50 %")
p("   Escalón MC | llegadas | sostiene sí / no / sin desenlace | % sostiene (m1 / m2) | x2 antes de -50 %: % (m1 / m2) | vel. mediana (min desde el anterior) sostienen vs caen | vol 5 min mediano sostienen vs caen")
def pc(S, k):
    Z = [a for a in S if a[k] is not None]; return (sum(a[k] for a in Z) / len(Z) * 100) if Z else float("nan")
def tramo(L):
    if L < 300000: return L                       # 10k exactos hasta 300k
    if L < 1000000: return L // 50000 * 50000      # se agrupan de a 50k entre 300k y 1M (pocos casos por escalón)
    if L < 3000000: return L // 250000 * 250000
    return 3000000
por = collections.defaultdict(list)
for a in A: por[tramo(a["L"])].append(a)
TAB = {}
for L in sorted(por):
    S = por[L]; m1 = [a for a in S if a["ts"] < corte]; m2 = [a for a in S if a["ts"] >= corte]
    si = [a for a in S if a["sube"]]; no = [a for a in S if a["sube"] is False]
    vs = lambda Z: f"{st.median([a['vel'] for a in Z if a['vel'] is not None]):.0f}" if [a for a in Z if a['vel'] is not None] else "-"
    vv = lambda Z: f"{st.median([a['vol5'] for a in Z])/1e3:.1f}k" if Z else "-"
    TAB[L] = (pc(m1, "sube"), pc(m1, "x2"), len(m1))
    hasta = {L: L + PASO} if L < 300000 else {}
    nombre = f"{L/1e3:.0f}-{(L + (PASO if L < 300000 else 50000 if L < 1000000 else 250000 if L < 3000000 else 1e12))/1e3:.0f}k" if L < 3000000 else "3M+"
    p(f"   {nombre:11s} | {len(S):5d} | {len(si):4d} / {len(no):4d} / {len(S)-len(si)-len(no):3d} | {pc(S,'sube'):3.0f} % ({pc(m1,'sube'):3.0f} / {pc(m2,'sube'):3.0f}) | {pc(S,'x2'):3.0f} % ({pc(m1,'x2'):3.0f} / {pc(m2,'x2'):3.0f}) | {vs(si):>4s} vs {vs(no):>4s} | {vv(si)} vs {vv(no)}")
open("datos/estudios/integral/escalones_3dic.txt", "w").write("\n".join(out) + "\n")
json.dump([{k: a[k] for k in a if k != "v"} for a in A], open("datos/estudios/integral/escalones.json", "w"))
print("\n".join(out))

# 2) REGLA POR ESCALONES aplicada a toda la base. Entrada: primera llegada del token a un escalón dentro del rango elegido, opcionalmente
# con velocidad <= corte (min desde el escalón anterior; cortes = terciles de m1). Entra al cierre de la vela siguiente.
# Salida por escalones: vende cuando el cierre cae k escalones bajo el escalón más alto alcanzado (vende al peor entre ese cierre y la apertura siguiente).
usd = lambda m: 20 * m * 0.94 - 20
def simular(a, k):
    v = a["v"]; i = a["i"] + 1
    if i >= len(v): return None
    p_in = v[i][4]; mc_in = a["L"] * p_in / a["p"] if a["p"] else None
    mx = a["L"]; f = (a["L"] / a["p"]) if a["p"] else 0   # MC por unidad de precio (aprox. desde la llegada)
    for j in range(i + 1, len(v)):
        mc = v[j][4] * f; mx = max(mx, esc(mc))
        if mc < mx - k * PASO * max(1, mx // 100000 if mx >= 300000 else 1):
            nx = v[j + 1][1] if j + 1 < len(v) else v[j][4]
            return min(v[j][4], nx) / p_in
    return v[-1][4] / p_in
VEL = sorted(a["vel"] for a in A if a["vel"] is not None and a["ts"] < corte)
qv = VEL[len(VEL) // 3]
p(f"\n2) REGLA POR ESCALONES (1 entrada por token, 20 USD, 6 %, entra al cierre de la vela siguiente). Velocidad rápida = <= {qv:.0f} min desde el escalón anterior (tercil de m1)")
for lo, hi in ((20000, 50000), (50000, 100000), (100000, 300000), (300000, 1000000), (20000, 300000)):
    for rapida in (False, True):
        E = {}
        for a in sorted(A, key=lambda a: (a["tok"], a["t"])):
            if a["tok"] in E or not lo <= a["L"] < hi: continue
            if rapida and (a["vel"] is None or a["vel"] > qv): continue
            E[a["tok"]] = a
        for k in (1, 2, 3):
            R = [(a, usd(m)) for a in E.values() if (m := simular(a, k)) is not None]
            if len(R) < 20: continue
            s = sorted((u for a, u in R), reverse=True)
            m1 = sum(u for a, u in R if a["ts"] < corte); m2 = sum(u for a, u in R if a["ts"] >= corte)
            p(f"   entrada escalón {lo/1e3:.0f}-{hi/1e3:.0f}k {'rápida' if rapida else 'cualquiera':10s} salida al caer {k} escalón(es) | n {len(R):4d} | {sum(s):+7.0f} USD | sin top3 {sum(s[3:]):+7.0f} | m1 {m1:+6.0f} m2 {m2:+6.0f} | gana {sum(u > 0 for a, u in R)/len(R)*100:3.0f} %")
open("datos/estudios/integral/escalones_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out[out.index(next(x for x in out if x.startswith(chr(10) + '2)'))):]))
