"""Solana: patrón del éxito de los tokens A (Fran 6-dic 03:56 UTC: "por ganar es que son interesantes, ahí puede estar el patrón del éxito").
Estudio aparte, paper. Dos pasos, el patrón se APRENDE en C y se PRUEBA sin cambiarlo en V + M (fuera de muestra real):
  Paso 1 (C = tokens que operaron las billeteras A, sesgado por ganar): en cada cruce de nivel de MC, rasgos SOLO del pasado; qué rasgos
         separan a los que hacen x3 en las 16 h siguientes de los que no (dentro de C). Se eligen filtros y su salida usando SOLO C.
  Paso 2 (V = escaneo que pasó 0,1M, entradas desde visto; M = migraciones frescas del grabador): mismos filtros, mismos cortes, misma salida.
         ¿Los que cumplen el patrón A aciertan más que los que no? ¿Ganan plata? Mitades al azar (1.000), sin top3, cartera 100, reinvirtiendo.
Umbrales de selección (n >= 30, lift >= 1,5x, horizonte 16 h, ganador = x3): CRITERIO mío, fijado antes de mirar el paso 2."""
import time, gzip, json, glob, os, re, random, statistics as st, collections, numpy as np
COST = float(os.environ.get("COST", .06)); NPART = int(os.environ.get("NPART", 1000)); SAL = os.environ.get("SALIDA", "datos/estudios/integral/solana_patron_A.txt")
out = []
def pr(*z): out.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def leer(pat):
    for f in sorted(glob.glob(pat)):
        try:
            for l in gzip.open(f, "rt"):
                try: yield json.loads(l)
                except ValueError: pass
        except Exception: pass
def limpia(v):
    # 6-dic 08:45 UTC (auditoría MIG-V): antes se quitaban TODAS las velas con volumen < 50 USD y toda caída > 5x frente a un solo
    # vecino; tras un rug las velas siguientes tienen poco volumen → la caída final DESAPARECÍA (29/71 tokens en x0,04 contados como x1).
    # Ahora: velas de poco volumen se quitan solo si SUBEN (picos de una compra chica); las caídas se conservan salvo que estén aisladas
    # con vecinos a AMBOS lados que vuelven > 5x arriba.
    v = sorted({x[0]: x for x in v if x[4] > 0 and x[1] > 0}.values()); w = []
    for x in v:
        if x[5] < 50 and w and x[4] > w[-1][4]: continue
        w.append(x)
    o = []
    for i, x in enumerate(w):
        a = w[i - 1][4] if i else None; b = w[i + 1][4] if i + 1 < len(w) else None
        vec = [y for y in (a, b) if y]
        if vec and max(x[4], x[1]) > 5 * max(vec): continue
        if a and b and x[4] < min(a, b) / 5: continue
        o.append(x)
    if len(o) > 2:
        sost = max(min(o[i][4], o[i + 1][4]) for i in range(len(o) - 1))
        o = [x for x in o if x[4] <= 3 * sost and x[1] <= 3 * sost]
    return o
def serie(tok, u, t0, v, desde=None, sup=1e9):
    v = limpia(v)
    if desde: v = [x for x in v if x[0] >= desde - 300]
    if len(v) < 5: return None
    a = np.array(v, dtype=float)
    return dict(tok=tok, u=u, t0=t0, ts=a[:, 0], o=a[:, 1], c=a[:, 4], vo=a[:, 5], mc=a[:, 4] * sup / 1e6)
# suministro: pump/bonk/moon = 1e9; si no, fdv / último cierre horario del pool (datos hora, como solana_grupos_mc.py)
SUP = {}
for d in leer("datos/estudios/solana_hist/hora/velas_*.jsonl.gz"):
    for p in d.get("pools") or []:
        vh = p.get("vh") or []
        if p.get("fdv") and vh and vh[-1][4]: SUP.setdefault(d["tok"], p["fdv"] / vh[-1][4]); break
def sup_de(t): return 1e9 if re.search(r"(pump|bonk|moon)$", t) else SUP.get(t)
T = []; sin_sup = 0
for d in leer("datos/estudios/solana_hist/vida/velas_*.jsonl.gz"):
    if not d["pools"]: continue
    if not sup_de(d["tok"]): sin_sup += 1; continue
    p = d["pools"][0]; v = (p.get("v") or []) + (p.get("v5") or [])
    s = serie(d["tok"], "V", p["creado"], v, sup=sup_de(d["tok"]))
    if s: s["visto"] = d["visto_ts"]; s["sym"] = d["sym"]; T.append(s)
vistos = {s["tok"] for s in T}
for d in leer("datos/estudios/creadores_min/velas_*.jsonl.gz"):
    if not d["tok"].endswith("pump") or d["tok"] in vistos: continue
    v = sum([(p.get("v") or []) for p in d["pools"]], []); t0 = min((p["creado"] for p in d["pools"] if p.get("creado")), default=None)
    s = serie(d["tok"], "C", t0, v) if t0 else None
    if s: s["visto"] = 0; s["sym"] = d["sym"]; T.append(s); vistos.add(d["tok"])
m_raras = []
NAC = json.load(open("datos/estudios/solana_migraciones/nacimientos_grabador.json")) if os.path.exists("datos/estudios/solana_migraciones/nacimientos_grabador.json") else {}
for d in leer("datos/estudios/solana_migraciones/velas.jsonl.gz"):
    # M COMPLETO: no se quita ningún token que también esté en V o C (quitarlos sesga M; auditoría 5-dic 23:35 UTC). En V se quitan los de M.
    if not d["tok"].endswith("pump"): continue
    # edad desde el NACIMIENTO (create del grabador) como en C; si el grabador no vio el create, edad desconocida (NaN: no cumple filtros de edad)
    s = serie(d["tok"], "M", float(NAC.get(d["tok"], "nan")), d["v"], desde=int(d["mig_ts"]))
    # auditoría 5-dic 23:55 UTC: algunas "migraciones" traen velas que arrancan en 1-90M (no es un token recién migrado, ~0,03M):
    # se dejan fuera (si la 1.ª vela pasa 0,15M no es una migración fresca).
    if s and not (0.01 <= s["mc"][0] <= 0.15): m_raras.append(d["tok"]); continue  # 6-dic: también 1.ª vela casi en 0 (pool recién creado, velas rotas)
    if int(d["mig_ts"]) > time.time() - 17 * 3600: continue  # aún sin 16 h de vida: el resultado no está completo
    if s: s["visto"] = 0; s["sym"] = d.get("sym", "?"); T.append(s); vistos.add(d["tok"])
enM = {s["tok"] for s in T if s["u"] == "M"}
T = [s for s in T if not (s["u"] in "VC" and s["tok"] in enM)]
for s in T: s["mx"] = s["mc"].max()
U = collections.Counter(s["u"] for s in T)
pr(f"SOLANA VIDA COMPLETA: tokens con velas {len(T)} | V escaneo pasaron 0,1M {U['V']} | C creadores (SESGADO, solo descriptivo) {U['C']} | M migraciones grabador {U['M']}")
pr(f"V sin suministro conocido (fuera): {sin_sup} | M con 1.ª vela > 0,15M (no es migración fresca, fuera): {len(m_raras)}")
pr("Un CRUCE exige ver el nivel cruzado: la vela anterior por debajo (si la serie ya arranca arriba, no cuenta)")
pr(f"Costos {COST*100:.0f} % | entrada apertura de la vela siguiente | salidas en cierres | V entra solo desde que el escaneo lo vio")


NIVA = [0.03, 0.05, 0.1, 0.2, 0.3, 0.5, 1]
H = 16 * 3600
def rasgos(s, k):
    ts, c, vo, mc = s["ts"], s["c"], s["vo"], s["mc"]; t = ts[k]
    def volw(m): return vo[(ts > t - m * 60) & (ts <= t)].sum() / (mc[k] * 1e6)
    def sube(m): return c[k] / c[max(0, np.searchsorted(ts, t - m * 60))] - 1
    pk = c[:k + 1].max(); dd = 0; hi = c[0]
    for x in c[:k + 1]: hi = max(hi, x); dd = max(dd, 1 - x / hi)
    m3 = np.nonzero(mc[:k + 1] >= 0.03)[0]
    return dict(edad=(t - s["t0"]) / 3600, vol5=volw(5), vol15=volw(15), vol60=volw(60), dd=dd, cae_pico=1 - c[k] / pk,
                sube15=sube(15), sube60=sube(60), act15=((ts > t - 900) & (ts <= t)).sum() / 15.0,
                min_desde_003=(t - ts[m3[0]]) / 60 if len(m3) else -1)
RAS = ["edad", "vol5", "vol15", "vol60", "dd", "cae_pico", "sube15", "sube60", "act15", "min_desde_003"]
def gana(s, k, mult=3):
    j = (s["ts"] > s["ts"][k]) & (s["ts"] <= s["ts"][k] + H)
    return bool(j.any() and s["c"][j].max() >= mult * s["c"][k])
SIG = []
for s in T:
    for L in NIVA:
        m = s["mc"] >= L
        if not m.any(): continue
        k = int(np.argmax(m))
        if k == 0 or k + 1 >= len(s["c"]): continue
        if s["u"] == "V" and (s["ts"][k] < s["visto"] or L < 0.1): continue
        SIG.append(dict(s=s, k=k, L=L, g3=gana(s, k), g2=gana(s, k, 2), **rasgos(s, k)))
C = [x for x in SIG if x["s"]["u"] == "C"]; P = [x for x in SIG if x["s"]["u"] in "VM"]
pr(f"\nSEÑALES (primer cruce de nivel): C {len(C)} | V+M {len(P)} (V {sum(x['s']['u']=='V' for x in P)}, M {sum(x['s']['u']=='M' for x in P)})")
pr("Ganador = x3 por cierre dentro de las 16 h siguientes al cruce (mismo horizonte en C, V y M)")
pr("\nPASO 1) DENTRO DE C (tokens A): % ganador por tercil de cada rasgo (terciles calculados en C, por nivel)")
FIL = []
for L in NIVA:
    X = [x for x in C if x["L"] == L]
    if len(X) < 90: continue
    base = sum(x["g3"] for x in X) / len(X)
    pr(f"  {L:g}M | n {len(X)} | ganador base C {100*base:.0f} %")
    Q = {r: np.quantile([x[r] for x in X], [1/3, 2/3]) for r in RAS}
    filtros = []
    for r in RAS:
        a, b = Q[r]
        filtros += [(f"{r}<={a:.3g}", lambda x, r=r, a=a: x[r] <= a), (f"{r}>={b:.3g}", lambda x, r=r, b=b: x[r] >= b),
                    (f"{r} medio", lambda x, r=r, a=a, b=b: a < x[r] < b)]
    simples = []
    for fn, f in filtros:
        Y = [x for x in X if f(x)]
        if len(Y) < 30: continue
        w = sum(x["g3"] for x in Y) / len(Y); simples.append((w, fn, f, len(Y)))
    for r in RAS:
        z = [t for t in simples if t[1].startswith(r + "<") or t[1].startswith(r + ">") or t[1].startswith(r + " ")]
        if z: pr("     " + r + ": " + " | ".join(f"{t[1].split(r)[1].strip() or t[1]} {100*t[0]:.0f} %" for t in z))
    # cruces de dos rasgos entre los 6 simples con más lift
    top = sorted(simples, key=lambda t: -t[0])[:6]
    combos = list(simples)
    for i in range(len(top)):
        for j in range(i + 1, len(top)):
            if top[i][1].split("<")[0].split(">")[0].split(" ")[0] == top[j][1].split("<")[0].split(">")[0].split(" ")[0]: continue
            f = (lambda x, f1=top[i][2], f2=top[j][2]: f1(x) and f2(x)); Y = [x for x in X if f(x)]
            if len(Y) >= 30: combos.append((sum(x["g3"] for x in Y) / len(Y), top[i][1] + " y " + top[j][1], f, len(Y)))
    elegidos = [t for t in sorted(combos, key=lambda t: -t[0]) if t[0] >= 1.5 * base][:5]
    for w, fn, f, n in elegidos:
        FIL.append(dict(L=L, fn=fn, f=f, wC=w, nC=n, baseC=base)); pr(f"     ELEGIDO en C: {fn} | n {n} | ganador {100*w:.0f} % (base {100*base:.0f} %)")
pr(f"  filtros elegidos en C: {len(FIL)} (lift >= 1,5x, n >= 30; criterio)")

def sal(s, k, tp=None, fl=None, tr=None, tm=None):
    c, o, ts = s["c"], s["o"], s["ts"]
    e = o[k + 1]; mx = e
    for j in range(k + 1, len(c)):
        fill = min(c[j], o[j + 1] if j + 1 < len(o) else c[j])
        if tp and c[j] >= tp * e: return tp - 1 - COST, ts[k], ts[j]
        if fl and c[j] <= fl * e: return fill / e - 1 - COST, ts[k], ts[j]
        if tr and mx >= tr[0] * e and c[j] <= mx * (1 - tr[1]): return fill / e - 1 - COST, ts[k], ts[j]
        if tm and ts[j] - ts[k + 1] >= tm * 3600: return fill / e - 1 - COST, ts[k], ts[j]
        mx = max(mx, c[j])
    return c[-1] / e - 1 - COST, ts[k], ts[-1]
EX = {}
for tp in (1.5, 2, 3, 5):
    for fl in (.8, .65, .5):
        for tm in (24, None): EX[f"TP x{tp:g} / piso -{round((1-fl)*100)} %" + ("" if tm is None else f" / máx {tm} h")] = dict(tp=tp, fl=fl, tm=tm)
for a in (1.3, 2, 3):
    for t in (.3, .5): EX[f"trailing {round(t*100)} % desde x{a:g} / piso -35 %"] = dict(tr=(a, t), fl=.65)
CACHE = {}
def res(x, en):
    key = (id(x), en)
    if key not in CACHE: CACHE[key] = sal(x["s"], x["k"], **EX[en])
    return CACHE[key]
def cartera(r, reinv=False):
    r = sorted(r, key=lambda z: z[1]); ab = []; caja = 100.0
    for x, t0, t1 in r:
        ab = [a for a in ab if a[0] > t0]
        if len(ab) >= 5: continue
        tam = max(0.0, (caja + sum(a[1] for a in ab)) / 5) if reinv else 20
        caja += tam * x; ab.append((t1, tam))
    return caja - 100
def sintop3(X, R):
    by = collections.defaultdict(float)
    for x, r in zip(X, R): by[x["s"]["tok"]] += 20 * r[0]
    top = sorted(by, key=lambda t: -by[t])[:3]
    return sum(v for t, v in by.items() if t not in top)
pr("\n   Salida de cada filtro: la mejor en C (C tiene su plata sesgada; solo se usa para ELEGIR, nunca como resultado)")
for F in FIL:
    X = [x for x in C if x["L"] == F["L"] and F["f"](x)]
    F["en"], F["totC"] = max(((en, sum(20 * res(x, en)[0] for x in X)) for en in EX), key=lambda z: z[1])
rng = random.Random(6)
pr("\nPASO 2) PRUEBA EN V + M (sin sesgo), MISMO filtro, MISMOS cortes, MISMA salida elegidos en C")
pr("   nivel | filtro (de C) | salida (de C) | ganador C → V+M cumple / V+M no cumple | n V+M | total 20 USD | V / M | sin top3 | cartera 100 | reinvirtiendo | mitades ambas + | BASE sin filtro misma salida")
pos = 0; filas = []
for F in FIL:
    PL = [x for x in P if x["L"] == F["L"]]; X = [x for x in PL if F["f"](x)]; NX = [x for x in PL if not F["f"](x)]
    if len(X) < 10: pr(f"   {F['L']:g}M | {F['fn']} | n V+M {len(X)} (<10, sin prueba)"); continue
    R = [res(x, F["en"]) for x in X]; tot = sum(20 * r[0] for r in R); pos += tot > 0
    uu = collections.defaultdict(float)
    for x, r in zip(X, R): uu[x["s"]["u"]] += 20 * r[0]
    toks = sorted({x["s"]["tok"] for x in X}); ok = 0
    for _ in range(NPART):
        A = set(rng.sample(toks, len(toks) // 2))
        a = sum(20 * r[0] for x, r in zip(X, R) if x["s"]["tok"] in A); b = tot - a; ok += a > 0 and b > 0
    base = sum(20 * res(x, F["en"])[0] for x in PL)
    w1 = 100 * sum(x["g3"] for x in X) / len(X); w0 = 100 * sum(x["g3"] for x in NX) / max(1, len(NX))
    pr(f"   {F['L']:g}M | {F['fn']} | {F['en']} | {100*F['wC']:.0f} % → {w1:.0f} % / {w0:.0f} % | {len(X)} ({len(toks)} tokens) | {tot:+.0f} | "
       f"V {uu.get('V',0):+.0f} / M {uu.get('M',0):+.0f} | {sintop3(X, R):+.0f} | {cartera(R):+.0f} | {cartera(R, True):+.0f} | {100*ok/NPART:.0f} % | "
       f"BASE sin filtro n {len(PL)} {base:+.0f}")
    filas.append((F, w1, w0, tot))
probados = len(filas)
pr(f"\n   filtros probados en V+M: {probados} | positivos en total: {pos} | aciertan más que el resto del nivel: {sum(w1 > w0 for F, w1, w0, t in filas)}")
os.makedirs(os.path.dirname(SAL), exist_ok=True); open(SAL, "w").write("\n".join(out) + "\n")
