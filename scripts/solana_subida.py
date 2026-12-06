"""Solana: cobrar MIENTRAS sube (Fran 6-dic 08:45 UTC: "el estudio se debe enfocar en cómo era el comportamiento mientras iba subiendo;
la mayoría muere y la oportunidad es sacar platica mientras suben"). Estudio aparte, paper, solo lectura.

Fuente: trades del grabador (rama datos-solana-min, logsSubscribe pump.fun): cada compra/venta con billetera, SOL y precio, al segundo.
Solo ve la curva de pump.fun (hasta migrar); al migrar la posición se cierra al último precio de la curva (se cuenta aparte).

MOMENTO DE SUBIDA (criterio): precio >= 1,5x su mínimo de los últimos 5 min y >= 8 trades en el último minuto; 1 momento por token cada 5 min.
ENTRADA: primer trade de OTRO >= 2 s después del momento (latencia), a su precio. Salidas sobre precios de trades reales posteriores:
TP se paga al nivel; piso/trailing/tiempo al precio del trade que lo dispara (sin limpiar: un rug se ve completo). Costos 6 % (y 2 % aparte).
RASGOS (solo pasado, último minuto y 5 min): trades, compradores distintos, nuevos, % compra en SOL, compra más grande / compras, aceleración,
SOL movido, edad, cuánto subió, si el creador ya vendió, avance de la curva (MC en SOL).
MÉTODO de Fran: 1) todo junto → patrón; 2) mitades al azar (1.000 particiones por token) + sin top3; 3) fuera de muestra honesto
(elegir en mitad A, medir en B, 200 veces). Cartera 100 USD (5 x 20) y reinvirtiendo. BASE sin filtro rotulada."""
import glob, gzip, json, os, sys, random, collections, statistics as st, subprocess
import numpy as np
D = os.environ.get("RAMA", "/tmp/rama_solana")
SAL = os.environ.get("SALIDA", "datos/estudios/integral/solana_subida.txt")
COST = float(os.environ.get("COST", .06)); NPART = int(os.environ.get("NPART", 1000))
out = []
def pr(*z): out.append(" ".join(str(y) for y in z)); print(*z, flush=True)
if not os.path.isdir(f"{D}/solana_min"):
    subprocess.run(f"git clone -q --depth 1 --branch datos-solana-min $(git remote get-url origin) {D}", shell=True, check=True)
TR = collections.defaultdict(dict); CRE = {}; MIG = {}
for f in sorted(glob.glob(f"{D}/solana_min/2026-*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: e = json.loads(l)
            except ValueError: continue
            ty = e.get("txType"); m = e.get("mint")
            if ty in ("buy", "sell") and e.get("precio") and e.get("sig"): TR[m][e["sig"]] = (e["t"], ty == "buy", e.get("sol") or 0.0, e["precio"], e.get("trader"))
            elif ty == "create": CRE[m] = e.get("traderPublicKey")
            elif ty == "migrate" and e.get("t"): MIG.setdefault(m, e["t"])
    except (EOFError, OSError): pass
pr(f"SOLANA DURANTE LA SUBIDA (trades del grabador): tokens con trades {len(TR)} | con create visto {sum(m in CRE for m in TR)} | migraron {sum(m in MIG for m in TR)}")
pr(f"Momento de subida: precio >= 1,5x mínimo 5 min y >= 8 trades en 60 s (criterio) | entrada 1.er trade >= 2 s después | costos {COST*100:.0f} %")
EV = []; raros = 0
for m, dd in TR.items():
    L = sorted(dd.values())
    if len(L) < 30: continue
    if max(x[3] for x in L) * 1e9 > 450: raros += 1; continue  # auditoría 6-dic: MC > fin de curva (~310-410 SOL al migrar) = precio imposible en la curva
    t = np.array([x[0] for x in L]); p = np.array([x[3] for x in L]); b = np.array([x[1] for x in L]); s = np.array([x[2] for x in L])
    w = [x[4] for x in L]; cre = CRE.get(m); visto = set(); nuevo = np.zeros(len(L), bool)
    for i, x in enumerate(w):
        if x not in visto: nuevo[i] = True; visto.add(x)
    cre_vende = np.array([(not b[i]) and w[i] == cre for i in range(len(L))]).cumsum() > 0 if cre else np.zeros(len(L), bool)
    tmig = MIG.get(m, 1e18); ult = -1e9; j5 = 0; j60 = 0
    for i in range(len(L)):
        if t[i] >= tmig: break
        while t[j5] < t[i] - 300: j5 += 1
        while t[j60] < t[i] - 60: j60 += 1
        if t[i] - ult < 300 or i - j60 + 1 < 8: continue
        mn = p[j5:i + 1].min()
        if p[i] < 1.5 * mn: continue
        k = i + 1
        while k < len(L) and t[k] < t[i] + 2: k += 1
        if k >= len(L) or t[k] >= tmig: continue
        ult = t[i]
        sl = slice(j60, i + 1); bs = s[sl][b[sl]]; ss = s[sl][~b[sl]]
        h30 = (t[sl] > t[i] - 30).sum(); a30 = (t[sl] <= t[i] - 30).sum()
        EV.append(dict(m=m, t=t[i], k=k, T=t, P=p, mig=tmig,
            trades60=i - j60 + 1, compradores60=len({w[q] for q in range(j60, i + 1) if b[q]}), nuevos60=int(nuevo[sl].sum()),
            compra_pct=bs.sum() / max(1e-9, bs.sum() + ss.sum()), ballena=(bs.max() / bs.sum()) if bs.size and bs.sum() > 0 else 1.0,
            acelera=h30 / max(1, a30), sol60=float(s[sl].sum()), edad=(t[i] - t[0]) / 60, subio=p[i] / mn, creador_vendio=float(cre_vende[i]),
            mc_sol=p[i] * 1e9))
pr(f"momentos de subida: {len(EV)} en {len({e['m'] for e in EV})} tokens | tokens fuera por MC imposible (> 450 SOL en la curva): {raros}")
def sal(e, tp=None, fl=None, tr=None, tm=None):
    T, P, k = e["T"], e["P"], e["k"]; en = P[k]; mx = en; t0 = T[k]
    for j in range(k + 1, len(P)):
        if T[j] >= e["mig"]: return P[j - 1] / en - 1 - COST, t0, T[j - 1], "migró"
        x = P[j]
        if tp and x >= tp * en: return tp - 1 - COST, t0, T[j], "tp"
        if fl and x <= fl * en: return x / en - 1 - COST, t0, T[j], "piso"
        if tr and mx >= tr[0] * en and x <= mx * (1 - tr[1]): return x / en - 1 - COST, t0, T[j], "trail"
        if tm and T[j] - t0 >= tm * 60: return x / en - 1 - COST, t0, T[j], "tiempo"
        mx = max(mx, x)
    return P[-1] / en - 1 - COST, t0, T[-1], "fin datos"
EX = {}
for tp in (1.3, 1.5, 2, 3):
    for fl in (.85, .8, .7):
        for tm in (10, 60, None): EX[f"TP +{round((tp-1)*100)} % / piso -{round((1-fl)*100)} %" + ("" if tm is None else f" / máx {tm} min")] = dict(tp=tp, fl=fl, tm=tm)
for a in (1.2, 1.5):
    for t_ in (.2, .3): EX[f"trailing {round(t_*100)} % desde +{round((a-1)*100)} % / piso -20 %"] = dict(tr=(a, t_), fl=.8)
RAS = ["trades60", "compradores60", "nuevos60", "compra_pct", "ballena", "acelera", "sol60", "edad", "subio", "mc_sol"]
Q = {r: np.quantile([e[r] for e in EV], [1/3, 2/3]) for r in RAS}
FIL = {"todos": lambda e: True, "creador no vendió": lambda e: e["creador_vendio"] == 0, "creador ya vendió": lambda e: e["creador_vendio"] == 1}
for r in RAS:
    a, b_ = Q[r]
    FIL[f"{r}<={a:.3g}"] = (lambda e, r=r, a=a: e[r] <= a); FIL[f"{r}>={b_:.3g}"] = (lambda e, r=r, b_=b_: e[r] >= b_)
    FIL[f"{r} medio"] = (lambda e, r=r, a=a, b_=b_: a < e[r] < b_)
for i1, r1 in enumerate(RAS):
    for r2 in RAS[i1 + 1:]:
        for s1 in (0, 1):
            for s2 in (0, 1):
                q1, q2 = Q[r1][s1 * 1], Q[r2][s2 * 1]
                FIL[f"{r1}{'<=' if s1 == 0 else '>='}{q1:.3g} y {r2}{'<=' if s2 == 0 else '>='}{q2:.3g}"] = (
                    lambda e, r1=r1, r2=r2, s1=s1, s2=s2, q1=q1, q2=q2: (e[r1] <= q1 if s1 == 0 else e[r1] >= q1) and (e[r2] <= q2 if s2 == 0 else e[r2] >= q2))
pr(f"filtros {len(FIL)} (terciles con todos los datos + cruces de dos rasgos) | salidas {len(EX)} | combinaciones {len(FIL)*len(EX)}")
CACHE = {}
def res(i, en):
    if (i, en) not in CACHE: CACHE[(i, en)] = sal(EV[i], **EX[en])
    return CACHE[(i, en)]
def cartera(R, reinv=False):
    R = sorted(R, key=lambda z: z[1]); ab = []; caja = 100.0
    for x, t0, t1, _ in R:
        ab = [a for a in ab if a[0] > t0]
        if len(ab) >= 5: continue
        tam = max(0.0, (caja + sum(a[1] for a in ab)) / 5) if reinv else 20
        caja += tam * x; ab.append((t1, tam))
    return caja - 100
def sintop3(I, R):
    by = collections.defaultdict(float)
    for i, r in zip(I, R): by[EV[i]["m"]] += 20 * r[0]
    top = sorted(by, key=lambda q: -by[q])[:3]
    return sum(v for q, v in by.items() if q not in top)
CAND = []; vistos = set()
for fn, f in FIL.items():
    I = [i for i, e in enumerate(EV) if f(e)]
    if len(I) < 30 or (fn != "todos" and len(I) == len(EV)) or frozenset(I) in vistos: continue
    vistos.add(frozenset(I))
    for en in EX:
        R = [res(i, en) for i in I]; CAND.append((sum(20 * r[0] for r in R), fn, en, I, R))
pr(f"combinaciones con n >= 30: {len(CAND)} | positivas en total: {sum(c[0] > 0 for c in CAND)}")
CAND.sort(key=lambda c: -c[0])
def linea(c):
    tot, fn, en, I, R = c; mot = collections.Counter(r[3] for r in R)
    return (f"   {fn} | {en} | {len(I)} ({len({EV[i]['m'] for i in I})} tokens) | acierto {100*sum(r[0] > 0 for r in R)/len(R):.0f} % | {tot:+.0f} | "
            f"sin top3 {sintop3(I, R):+.0f} | cartera 100 {cartera(R):+.0f} | reinvirtiendo {cartera(R, True):+.0f} | salidas {dict(mot)}")
pr("\n1) PATRÓN (todo junto): las 25 mejores por total (20 USD por entrada)")
for c in CAND[:25]: pr(linea(c))
pr(f"\n2) VALIDACIÓN de las 25 mejores: {NPART} mitades al azar por token: % con AMBAS mitades positivas | peor mitad mediana")
rng = random.Random(7)
for tot, fn, en, I, R in CAND[:25]:
    toks = sorted({EV[i]["m"] for i in I}); ok = 0; peor = []
    for _ in range(NPART):
        A = set(rng.sample(toks, len(toks) // 2)); a = sum(20 * r[0] for i, r in zip(I, R) if EV[i]["m"] in A); b_ = tot - a
        ok += a > 0 and b_ > 0; peor.append(min(a, b_))
    pr(f"   {fn} | {en} | ambas + {100*ok/NPART:.0f} % | peor mitad mediana {st.median(peor):+.0f} | sin top3 {sintop3(I, R):+.0f}")
pr("\n3) FUERA DE MUESTRA: 200 particiones; se elige la mejor (n >= 15) en la mitad A y se mide en la B")
TOKS = sorted({e["m"] for e in EV}); oos = []; eleg = collections.Counter()
for _ in range(200):
    A = set(rng.sample(TOKS, len(TOKS) // 2)); best = None
    for tot, fn, en, I, R in CAND:
        ra = [20 * r[0] for i, r in zip(I, R) if EV[i]["m"] in A]
        if len(ra) >= 15 and (best is None or sum(ra) > best[0]): best = (sum(ra), fn, en, I, R)
    if best:
        eleg[(best[1], best[2])] += 1; oos.append((best[0], sum(20 * r[0] for i, r in zip(best[3], best[4]) if EV[i]["m"] not in A)))
if oos:
    pr(f"   mitad A mediana {st.median(a for a, b_ in oos):+.0f} | mitad B (nueva) mediana {st.median(b_ for a, b_ in oos):+.0f} | B positiva en {100*sum(b_ > 0 for a, b_ in oos)/len(oos):.0f} %")
    for (fn, en), k in eleg.most_common(5): pr(f"   elegida {k} veces: {fn} | {en}")
pr("\n4) BASE sin filtro (entrar en todo momento de subida), mejores salidas:")
for c in [c for c in CAND if c[1] == "todos"][:5]: pr("   BASE sin filtro" + linea(c)[2:])
pr("\n5) AUDITORÍA: los 5 tokens que más aportan a la mejor combinación (entrada, salida, motivo)")
if CAND:
    tot, fn, en, I, R = CAND[0]; by = collections.defaultdict(list)
    for i, r in zip(I, R): by[EV[i]["m"]].append((i, r))
    for m in sorted(by, key=lambda q: -sum(20 * r[0] for i, r in by[q]))[:5]:
        for i, r in by[m][:3]:
            e = EV[i]; pr(f"   {m} | entrada MC {e['P'][e['k']]*1e9:.1f} SOL | resultado {r[0]*100:+.0f} % | {r[3]} | {(r[2]-r[1])/60:.1f} min")
os.makedirs(os.path.dirname(SAL), exist_ok=True); open(SAL, "w").write("\n".join(out) + "\n")
