"""Solana: evaluar TODO el rango de crecimiento desde 0,1M hasta donde llegue, mientras sube (Fran 6-dic 09:15 UTC: "si detectamos un rango
de crecimiento hay que evaluarlo ... evaluar todo desde 0,1M hasta donde sea mientras va subiendo y determinar patrones de salida").
Estudio aparte, paper. Fuente: velas de toda la vida (V = memes pump del escaneo que pasaron 0,1M; M = migraciones frescas del grabador),
limpieza corregida (no borra caídas). Señal = primer cruce de cada nivel (vela anterior por debajo). Rasgos SOLO del pasado:
velocidad = minutos desde que cruzó la MITAD de ese nivel; retroceso = peor caída en ese tramo. Entrada apertura de la vela siguiente;
salidas en cierres, llenado min(cierre, apertura siguiente), TP al nivel; costos 6 %. Por cada combinación: total, sin top3, mitades al azar
(1.000), cartera 100 (5x20), reinvirtiendo, y aparte el subconjunto que el escaneo YA había visto en ese momento (lo operable hoy) y M."""
import os
os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
T = [s for s in T if s["u"] in os.environ.get("UNIV", "VM") and re.search(r"(pump|bonk|moon)$", s["tok"])]
O = []
def p2(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
NIVR = [0.1, 0.15, 0.2, 0.3, 0.5, 0.8, 1, 1.5, 2, 3, 4]
S = []
for s in T:
    mc, ts, c = s["mc"], s["ts"], s["c"]
    for L in NIVR:
        m = mc >= L
        if not m.any(): continue
        k = int(np.argmax(m))
        if k == 0 or k + 1 >= len(c): continue
        mm = mc >= L / 2; k2 = int(np.argmax(mm))
        if k2 == 0 and mc[0] >= L / 2: continue  # no se vio el tramo desde la mitad
        hi = c[k2]; dd = 0
        for x in c[k2:k + 1]: hi = max(hi, x); dd = max(dd, 1 - x / hi)
        S.append(dict(s=s, k=k, L=L, vel=(ts[k] - ts[k2]) / 60, retro=dd, visto=s["u"] == "V" and ts[k] >= s["visto"]))
p2(f"SOLANA RANGO DE CRECIMIENTO: tokens V {sum(s['u']=='V' for s in T)} | M {sum(s['u']=='M' for s in T)} | cruces {len(S)} | costos {COST*100:.0f} %")
p2("Velocidad = minutos desde que cruzó la mitad del nivel; retroceso = peor caída en ese tramo (solo pasado)")
def sal(s, k, tp=None, fl=None, tr=None, tm=None):
    c, o, ts = s["c"], s["o"], s["ts"]; e = o[k + 1]; mx = e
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
        for tm in (6, None): EX[f"TP x{tp:g} / piso -{round((1-fl)*100)} %" + ("" if tm is None else f" / máx {tm} h")] = dict(tp=tp, fl=fl, tm=tm)
for a in (1.3, 1.5, 2):
    for t_ in (.2, .3, .4):
        for fl in (.8, .65): EX[f"trailing {round(t_*100)} % desde x{a:g} / piso -{round((1-fl)*100)} %"] = dict(tr=(a, t_), fl=fl)
VEL = [5, 10, 20, 40, 80, None]; RET = [.15, .3, .5, None]
CACHE = {}
def res(i, en):
    if (i, en) not in CACHE: CACHE[(i, en)] = sal(S[i]["s"], S[i]["k"], **EX[en])
    return CACHE[(i, en)]
def cartera(R, reinv=False):
    R = sorted(R, key=lambda z: z[1]); ab = []; caja = 100.0
    for x, t0, t1 in R:
        ab = [a for a in ab if a[0] > t0]
        if len(ab) >= 5: continue
        tam = max(0.0, (caja + sum(a[1] for a in ab)) / 5) if reinv else 20
        caja += tam * x; ab.append((t1, tam))
    return caja - 100
def s3(I, R):
    by = collections.defaultdict(float)
    for i, r in zip(I, R): by[S[i]["s"]["tok"]] += 20 * r[0]
    return sum(sorted(by.values())[:-3]), by
CAND = []
for L in NIVR:
    for v in VEL:
        for rt in RET:
            I = [i for i, x in enumerate(S) if x["L"] == L and (v is None or x["vel"] <= v) and (rt is None or x["retro"] <= rt)]
            if len(I) < 20: continue
            for en in EX:
                R = [res(i, en) for i in I]; CAND.append((sum(20 * r[0] for r in R), L, v, rt, en, I, R))
p2(f"combinaciones (nivel x velocidad x retroceso x salida) con n >= 20: {len(CAND)} | positivas: {sum(c[0] > 0 for c in CAND)} | positivas sin top3: {sum(s3(c[5], c[6])[0] > 0 for c in CAND)}")
rng = random.Random(11)
def fila(c, mitades=True):
    tot, L, v, rt, en, I, R = c; sin3, by = s3(I, R); ok = 0
    if mitades:
        toks = list(by)
        for _ in range(1000):
            A = set(rng.sample(toks, len(toks) // 2)); a = sum(x for t, x in by.items() if t in A); ok += a > 0 and tot - a > 0
    Iv = [(i, r) for i, r in zip(I, R) if S[i]["visto"]]; Im = [(i, r) for i, r in zip(I, R) if S[i]["s"]["u"] == "M"]
    return (f"   {L:g}M | vel <= {v if v else 'cualquiera'} min | retroceso <= {round(rt*100) if rt else 'cualquiera'} % | {en} | n {len(I)} | acierto {100*sum(r[0]>0 for r in R)/len(R):.0f} % | "
            f"{tot:+.0f} | sin top3 {sin3:+.0f} | cartera 100 {cartera(R):+.0f} | reinv {cartera(R, True):+.0f}" + (f" | mitades ambas + {ok/10:.0f} %" if mitades else "") +
            f" || ya visto por el escaneo: n {len(Iv)} {sum(20*r[0] for i, r in Iv):+.0f} | M grabador: n {len(Im)} {sum(20*r[0] for i, r in Im):+.0f}")
p2("\n1) MEJORES 30 por total (todo junto; incluye el posible sesgo del universo V, ver columnas 'ya visto' y 'M')")
CAND.sort(key=lambda c: -c[0])
for c in CAND[:30]: p2(fila(c))
p2("\n2) MEJORES 15 por SIN TOP3 (que no dependan de 3 tokens)")
for c in sorted(CAND, key=lambda c: -s3(c[5], c[6])[0])[:15]: p2(fila(c))
p2("\n3) MEJOR COMBINACIÓN POR NIVEL (por total), para ver el rango completo de crecimiento")
for L in NIVR:
    B = [c for c in CAND if c[1] == L]
    if B: p2(fila(max(B, key=lambda c: c[0])))
p2("\n4) PATRONES DE SALIDA: para las 3 mejores entradas (nivel+velocidad+retroceso), ranking de todas las salidas")
vistas = []
for c in CAND:
    key = (c[1], c[2], c[3])
    if key not in vistas: vistas.append(key)
    if len(vistas) == 3: break
for key in vistas:
    B = sorted([c for c in CAND if (c[1], c[2], c[3]) == key], key=lambda c: -c[0])
    p2(f"   entrada {key[0]:g}M, vel <= {key[1] or 'cualquiera'} min, retroceso <= {round(key[2]*100) if key[2] else 'cualquiera'} %: n {len(B[0][5])}")
    for c in B[:6] + B[-2:]: p2(f"      {c[4]}: {c[0]:+.0f} | sin top3 {s3(c[5], c[6])[0]:+.0f} | acierto {100*sum(r[0]>0 for r in c[6])/len(c[6]):.0f} %")
p2("\n5) FUERA DE MUESTRA: 200 particiones por token; se elige la mejor combinación (n >= 15) en la mitad A y se mide en la B")
TOKS = sorted({x["s"]["tok"] for x in S}); oos = []; eleg = collections.Counter()
for _ in range(200):
    A = set(rng.sample(TOKS, len(TOKS) // 2)); best = None
    for c in CAND:
        ra = [20 * r[0] for i, r in zip(c[5], c[6]) if S[i]["s"]["tok"] in A]
        if len(ra) >= 15 and (best is None or sum(ra) > best[0]): best = (sum(ra), c)
    if best:
        c = best[1]; eleg[(c[1], c[2], c[3], c[4])] += 1
        oos.append((best[0], sum(20 * r[0] for i, r in zip(c[5], c[6]) if S[i]["s"]["tok"] not in A)))
p2(f"   mitad A mediana {st.median(a for a, b in oos):+.0f} | mitad B (nueva) mediana {st.median(b for a, b in oos):+.0f} | B positiva en {100*sum(b > 0 for a, b in oos)/len(oos):.0f} %")
for (L, v, rt, en), k in eleg.most_common(5): p2(f"   elegida {k} veces: {L:g}M | vel <= {v} | retroceso <= {rt} | {en}")
p2("\n6) BASE sin filtro por nivel (comprar todo cruce), mejor salida — referencia")
for L in NIVR:
    B = [c for c in CAND if c[1] == L and c[2] is None and c[3] is None]
    if B: p2("   BASE sin filtro" + fila(max(B, key=lambda c: c[0]), False)[2:])
open("datos/estudios/integral/solana_rango.txt", "w").write("\n".join(O) + "\n")
