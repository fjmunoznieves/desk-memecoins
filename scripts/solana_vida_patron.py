"""Solana: patrón con la vida completa al minuto (Fran 5-dic 16:07 y 18:22 UTC). Estudio aparte, paper.
MÉTODO de Fran: 1) todo descargado; 2) medir TODO junto y sacar el patrón; 3) recién después mitades al azar (1.000 particiones) + sin top3.

Universos (cada uno se reporta aparte y luego junto):
  V  = 635 memes del escaneo que pasaron 0,1M (datos/estudios/solana_hist/vida): 4 días velas 1 min + resto de la vida en 5 min.
       Entradas SOLO desde que el escaneo lo vio (visto_ts): nada de mirar el futuro.
  C  = tokens de creadores (datos/estudios/creadores_min): tokens que operaron las billeteras A en un año; 1000 min por pool.
       SESGADO (auditoría 5-dic 21:55 UTC): A se eligió por ganar, y de sus tokens con velas 77 % cruza 0,03M (en el grabador ~10 % de los nacidos migra, ~0,03M).
       Solo DESCRIPTIVO (rutas); NO entra al patrón ni a la plata.
  M  = migraciones pump.fun del grabador (datos/estudios/solana_migraciones): sin sesgo; 1000 min desde la migración.
Señal = primer cruce de un nivel de MC (cierre). Rasgos al cruzar (solo pasado). Entrada = apertura de la vela siguiente.
Salidas en cierres; llenado min(cierre, apertura siguiente); TP se paga al nivel; costos 6 %. Velas limpias (vol >= 50 USD, sin saltos 5x
aislados, tope 3x el pico sostenido). Cartera 100 USD (5 x 20) y variante reinvirtiendo. Mitades al azar por token, sin top3 por token."""
import gzip, json, glob, os, re, random, statistics as st, collections, numpy as np
COST = float(os.environ.get("COST", .06)); NPART = int(os.environ.get("NPART", 1000)); SAL = os.environ.get("SALIDA", "datos/estudios/integral/solana_vida_patron.txt")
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
for d in leer("datos/estudios/solana_migraciones/velas.jsonl.gz"):
    # M COMPLETO: no se quita ningún token que también esté en V o C (quitarlos sesga M; auditoría 5-dic 23:35 UTC). En V se quitan los de M.
    if not d["tok"].endswith("pump"): continue
    s = serie(d["tok"], "M", int(d["mig_ts"]), d["v"], desde=int(d["mig_ts"]))
    # auditoría 5-dic 23:55 UTC: algunas "migraciones" traen velas que arrancan en 1-90M (no es un token recién migrado, ~0,03M):
    # se dejan fuera (si la 1.ª vela pasa 0,15M no es una migración fresca).
    if s and not (0.01 <= s["mc"][0] <= 0.15): m_raras.append(d["tok"]); continue  # 6-dic: también 1.ª vela casi en 0 (pool recién creado, velas rotas)
    if s: s["visto"] = 0; s["sym"] = d.get("sym", "?"); T.append(s); vistos.add(d["tok"])
# 6-dic: Z = mig180, muestra al azar de 50 migraciones/día en 180 días (scripts/mig180.py), mismo filtro de migración fresca que M.
# Solo se carga si UNIV pide Z (no cambia V/M/C de los estudios anteriores).
if "Z" in os.environ.get("UNIV", ""):
    zv = set()
    for d in leer("datos/estudios/mig180/velas_*.jsonl.gz"):
        if d["tok"] in zv or not d["tok"].endswith("pump"): continue
        zv.add(d["tok"])
        s = serie(d["tok"], "Z", int(d["mig_ts"]), (d.get("v") or []) + (d.get("v5") or []), desde=int(d["mig_ts"]))
        if s and not (0.01 <= s["mc"][0] <= 0.15): m_raras.append(d["tok"]); continue
        if s: s["visto"] = 0; s["sym"] = "?"; T.append(s)
enM = {s["tok"] for s in T if s["u"] == "M"}
T = [s for s in T if not (s["u"] in "VC" and s["tok"] in enM)]
for s in T: s["mx"] = s["mc"].max()
U = collections.Counter(s["u"] for s in T)
pr(f"SOLANA VIDA COMPLETA: tokens con velas {len(T)} | V escaneo pasaron 0,1M {U['V']} | C creadores (SESGADO, solo descriptivo) {U['C']} | M migraciones grabador {U['M']}")
pr(f"V sin suministro conocido (fuera): {sin_sup} | M con 1.ª vela > 0,15M (no es migración fresca, fuera): {len(m_raras)}")
pr("Un CRUCE exige ver el nivel cruzado: la vela anterior por debajo (si la serie ya arranca arriba, no cuenta)")
pr(f"Costos {COST*100:.0f} % | entrada apertura de la vela siguiente | salidas en cierres | V entra solo desde que el escaneo lo vio")

# 1) Descriptivo: de los que cruzan cada nivel, cuántos llegan al siguiente (todo junto y por universo)
NIV = [0.03, 0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1, 1.5, 2, 3, 4]
pr("\n1) EMBUDO: de los que CRUZAN un nivel (cierre), % que llega después a cada nivel (V solo cruces después de visto)")
pr("   nivel | n | " + " | ".join(f">={x:g}M" for x in (0.2, 0.5, 1, 2, 4)) + " | horas al pico (mediana)")
for L in NIV:
    for u in ("V", "M", "C sesgado"):
        X = []
        for s in T:
            if s["u"] != u[0]: continue
            k = int(np.argmax(s["mc"] >= L)) if (s["mc"] >= L).any() else None
            if k is None or k == 0 or (s["u"] == "V" and s["ts"][k] < s["visto"]): continue
            X.append((s, k))
        if len(X) < 10: continue
        cel = []
        for m in (0.2, 0.5, 1, 2, 4):
            cel.append(f"{100*sum(s['mc'][k:].max() >= m for s, k in X)/len(X):.0f} %" if m > L else "-")
        hp = st.median((s["ts"][k + np.argmax(s["mc"][k:])] - s["ts"][k]) / 3600 for s, k in X)
        pr(f"   {L:g}M [{u}] | {len(X)} | " + " | ".join(cel) + f" | {hp:.1f} h")

# 2) Señales: primer cruce de cada nivel + rasgos (solo pasado)
def rasgos(s, k):
    ts, c, vo, mc = s["ts"], s["c"], s["vo"], s["mc"]; t = ts[k]
    def volw(m): return vo[(ts > t - m * 60) & (ts <= t)].sum() / (mc[k] * 1e6)
    pk = c[:k + 1].max(); prev = c[:k + 1]
    dd = 0; hi = prev[0]
    for x in prev: hi = max(hi, x); dd = max(dd, 1 - x / hi)
    return dict(edad=(t - s["t0"]) / 3600, vol15=volw(15), vol60=volw(60), dd=dd, cae_pico=1 - c[k] / pk,
                sube60=c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1, hora=int((t // 3600) % 24))
S = []
for s in T:
    if s["u"] == "C": continue  # sesgado: fuera del patrón
    if s["u"] == "M" and len(s["c"]) > 2: S.append(dict(s=s, k=0, L=0.0, **rasgos(s, 0)))  # señal "migración" (nivel 0 = al migrar, el grabador la ve en vivo)
    for L in NIV:
        m = s["mc"] >= L
        if not m.any(): continue
        k = int(np.argmax(m))
        if k == 0: continue  # ya arrancaba arriba: no hubo cruce visible
        if k + 1 >= len(s["c"]) or (s["u"] == "V" and s["ts"][k] < s["visto"]): continue
        if s["u"] == "V" and L < 0.1: continue  # V se eligió por llegar a 0,1M: cruces menores a 0,1M en V tienen el resultado adentro
        S.append(dict(s=s, k=k, L=L, **rasgos(s, k)))
pr(f"\n2) SEÑALES (primer cruce de nivel, solo V y M; C sesgado queda fuera): {len(S)} | V {sum(x['s']['u'] == 'V' for x in S)} | M {sum(x['s']['u'] == 'M' for x in S)}")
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
for tp in (1.3, 1.5, 2, 3, 5):
    for fl in (.8, .65, .5):
        for tm in (1, 24, None): EX[f"TP x{tp:g} / piso -{round((1-fl)*100)} %" + ("" if tm is None else f" / máx {tm} h")] = dict(tp=tp, fl=fl, tm=tm)
for a in (1.3, 2, 3):
    for t in (.3, .5):
        for fl in (.8, .65, .5): EX[f"trailing {round(t*100)} % desde x{a:g} / piso -{round((1-fl)*100)} %"] = dict(tr=(a, t), fl=fl)
pr(f"   salidas probadas: {len(EX)}")
# filtros: cuantiles de cada rasgo calculados con TODO (Fran: medir todo junto)
RAS = ["edad", "vol15", "vol60", "dd", "cae_pico", "sube60"]
Q = {r: np.quantile([x[r] for x in S], [1/3, 2/3]) for r in RAS}
FIL = {"todos": lambda x: True}
for r in RAS:
    a, b = Q[r]
    FIL[f"{r}<={a:.3g}"] = (lambda x, r=r, a=a: x[r] <= a)
    FIL[f"{r}>={b:.3g}"] = (lambda x, r=r, b=b: x[r] >= b)
    FIL[f"{r} medio"] = (lambda x, r=r, a=a, b=b: a < x[r] < b)
for r1, r2 in (("vol15", "dd"), ("vol60", "edad"), ("sube60", "vol15"), ("cae_pico", "vol60"), ("edad", "dd")):
    for s1 in (0, 1):
        for s2 in (0, 1):
            q1, q2 = Q[r1][s1], Q[r2][s2]
            FIL[f"{r1}{'<=' if s1 == 0 else '>='}{q1:.3g} y {r2}{'<=' if s2 == 0 else '>='}{q2:.3g}"] = (
                lambda x, r1=r1, r2=r2, s1=s1, s2=s2, q1=q1, q2=q2: (x[r1] <= q1 if s1 == 0 else x[r1] >= q1) and (x[r2] <= q2 if s2 == 0 else x[r2] >= q2))
pr(f"   filtros: {len(FIL)} (terciles de cada rasgo con todos los datos + 20 cruces de dos rasgos) | niveles {len(NIV)} | combinaciones {len(FIL)*len(NIV)*len(EX)}")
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
def sintop3(R):
    by = collections.defaultdict(float)
    for tok, x in R: by[tok] += 20 * x
    top = sorted(by, key=lambda t: -by[t])[:3]
    return sum(20 * x for tok, x in R if tok not in top)
CAND = []
for L in [0.0] + NIV:
    SL = [x for x in S if x["L"] == L]
    vistos_f = set()
    for fn, f in FIL.items():
        X = [x for x in SL if f(x)]
        if len(X) < 30 or (len(X) < len(SL) and frozenset(map(id, X)) in vistos_f) or (fn != "todos" and len(X) == len(SL)): continue
        vistos_f.add(frozenset(map(id, X)))
        for en in EX:
            R = [res(x, en) for x in X]
            tot = sum(20 * r[0] for r in R)
            CAND.append((tot, L, fn, en, X, R))
pr(f"   combinaciones con n >= 30: {len(CAND)} | positivas en total: {sum(c[0] > 0 for c in CAND)}")
CAND.sort(key=lambda c: -c[0])
pr("\n3) PATRÓN (medido con TODO junto): las 25 mejores por total 20 USD c/u")
pr("   nivel | filtro | salida | n (tokens) | acierto | total 20 USD | sin top3 | cartera 100 (5x20) | reinvirtiendo | por universo V/C/M")
def linea(c):
    tot, L, fn, en, X, R = c
    RR = [(x["s"]["tok"], r[0]) for x, r in zip(X, R)]
    uu = collections.defaultdict(float)
    for x, r in zip(X, R): uu[x["s"]["u"]] += 20 * r[0]
    return (f"   {L:g}M | {fn} | {en} | {len(X)} ({len({x['s']['tok'] for x in X})}) | {100*sum(r[0] > 0 for r in R)/len(R):.0f} % | {tot:+.0f} | "
            f"{sintop3(RR):+.0f} | {cartera(R):+.0f} | {cartera(R, True):+.0f} | " + " ".join(f"{u} {uu.get(u, 0):+.0f}" for u in "VCM"))
for c in CAND[:25]: pr(linea(c))

# 4) Validación (después de elegir): 1.000 mitades al azar por token + sin top3, sobre las 25 mejores
pr(f"\n4) VALIDACIÓN de las 25 mejores: {NPART} particiones al azar por token (mitad A / mitad B). % de particiones con AMBAS mitades positivas;"
   " mediana de la peor mitad; y sin top3 del total")
rng = random.Random(5)
for c in CAND[:25]:
    tot, L, fn, en, X, R = c
    toks = sorted({x["s"]["tok"] for x in X}); ok = 0; peor = []
    for _ in range(NPART):
        A = set(rng.sample(toks, len(toks) // 2))
        a = sum(20 * r[0] for x, r in zip(X, R) if x["s"]["tok"] in A); b = sum(20 * r[0] for x, r in zip(X, R) if x["s"]["tok"] not in A)
        ok += a > 0 and b > 0; peor.append(min(a, b))
    RR = [(x["s"]["tok"], r[0]) for x, r in zip(X, R)]
    pr(f"   {L:g}M | {fn} | {en} | ambas + {100*ok/NPART:.0f} % | peor mitad mediana {st.median(peor):+.0f} | sin top3 {sintop3(RR):+.0f}")
VAL = [c for c in CAND[:25]]
# 6) Fuera de muestra honesto: en cada partición se ELIGE la mejor combinación con la mitad A y se mide en la mitad B (corrige el sesgo
# de elegir la mejor entre miles de combinaciones con los mismos datos).
pr(f"\n6) FUERA DE MUESTRA: en cada una de 200 particiones al azar se elige la mejor combinación (n >= 15) con la mitad A y se mide en la B")
TOKS = sorted({x["s"]["tok"] for x in S}); oos = []; elegidas = collections.Counter()
CC = CAND  # todas, no solo las positivas con todo (eso filtraría con el futuro)
for _ in range(200):
    A = set(rng.sample(TOKS, len(TOKS) // 2)); mejor = None
    for tot, L, fn, en, X, R in CC:
        ra = [20 * r[0] for x, r in zip(X, R) if x["s"]["tok"] in A]
        if len(ra) < 15: continue
        if mejor is None or sum(ra) > mejor[0]: mejor = (sum(ra), L, fn, en, X, R)
    if not mejor: continue
    _, L, fn, en, X, R = mejor; elegidas[(L, fn, en)] += 1
    oos.append((mejor[0], sum(20 * r[0] for x, r in zip(X, R) if x["s"]["tok"] not in A)))
if oos:
    pr(f"   particiones {len(oos)} | mitad A (donde se eligió) mediana {st.median(a for a, b in oos):+.0f} | mitad B (nueva) mediana {st.median(b for a, b in oos):+.0f}"
       f" | B positiva en {100*sum(b > 0 for a, b in oos)/len(oos):.0f} %")
    for (L, fn, en), k in elegidas.most_common(5): pr(f"   elegida {k} veces: {L:g}M | {fn} | {en}")
# 5) Línea base (rótulo obligatorio)
pr("\n5) BASE sin filtro (comprar todo cruce de nivel), para comparar: mejor salida por nivel")
for L in [0.0] + NIV:
    B = [c for c in CAND if c[1] == L and c[2] == "todos"]
    if B: b = B[0]; pr(f"   BASE sin filtro {L:g}M | {b[3]} | n {len(b[4])} | total {b[0]:+.0f}")
os.makedirs(os.path.dirname(SAL), exist_ok=True); open(SAL, "w").write("\n".join(out) + "\n")
