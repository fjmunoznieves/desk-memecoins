"""Fran 5-dic: 'donde está la plata' en Solana. La plata está en los primeros segundos/minutos (235 de 255 x2 ocurren en el 1.er minuto).
Prueba con TODOS los lanzamientos que grabó el grabador (rama datos-solana-min, trade por trade, sin elegir: sin sesgo de supervivencia).
Señal a los S segundos del primer trade con condiciones de compras / compradores únicos / SOL neto / subida.
Entrada = precio del primer trade >= señal + LAT s (latencia realista); salida TP / piso / tiempo, ejecutada al primer trade >= disparo + LAT s.
Costos 6 % ida y vuelta (comisión pump.fun 1 % x2 + prioridad + deslizamiento, criterio). Mitades por hora del lanzamiento.
Uso: python3 scripts/solana_segundos.py <dir con *.jsonl.gz del grabador>. Paper, solo lectura."""
import sys, glob, gzip, json, collections, itertools, statistics as st
import os; D = sys.argv[1]; LAT = float(os.environ.get("LAT", 2)); COST = float(os.environ.get("COST", .06))
tr = collections.defaultdict(list); creado = {}
for fn in sorted(glob.glob(f"{D}/*.jsonl.gz")):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            m = d.get("mint"); ty = d.get("txType")
            if ty == "create": creado.setdefault(m, d.get("t"))
            elif ty in ("buy", "sell") and d.get("precio"):
                tr[m].append((d.get("t") or d.get("ts"), ty == "buy", float(d.get("sol") or 0), float(d["precio"]), d.get("trader"), d.get("sig")))
    except (EOFError, OSError): pass
# dedupe por firma (turnos solapados) y ordenar; solo tokens cuyo nacimiento vimos (create) para no entrar a mitad de vida
L = {}
for m, x in tr.items():
    if m not in creado: continue
    seen = set(); y = []
    for r in sorted(x):
        if r[5] in seen: continue
        seen.add(r[5]); y.append(r)
    if y: L[m] = y
print(f"lanzamientos con nacimiento y trades: {len(L)}", file=sys.stderr)
def ejecuta(x, t, desde=0):
    for k in range(desde, len(x)):
        if x[k][0] >= t: return k
    return None
def sim(x, s, cond, tp, fl, tmax):
    t0 = x[0][0]; ts = t0 + s
    pre = [r for r in x if r[0] <= ts]
    if not pre or not cond(pre, x[0][3]): return None
    k = ejecuta(x, ts + LAT)
    if k is None: return None
    ent = x[k][3]
    for j in range(k + 1, len(x)):
        p = x[j][3] / ent; dtt = x[j][0] - x[k][0]
        if p >= tp or p <= fl or dtt >= tmax:
            q = ejecuta(x, x[j][0] + LAT, j)
            sal = x[q][3] if q is not None else x[-1][3]
            if p >= tp: sal = max(min(sal, x[j][3]), ent * tp * 0.97)  # TP: orden límite, como mucho 3 % de deslizamiento (criterio)
            return sal / ent - 1 - COST, x[k][0], x[j][0]
    return x[-1][3] / ent - 1 - COST, x[k][0], x[-1][0]  # fin de los datos: se vende al último precio
def c_compras(n): return lambda pre, p0: sum(r[1] for r in pre) >= n
def c_unicos(n): return lambda pre, p0: len({r[4] for r in pre if r[1]}) >= n
def c_neto(sol): return lambda pre, p0: sum(r[2] if r[1] else -r[2] for r in pre) >= sol
def c_sube(x): return lambda pre, p0: pre[-1][3] / p0 >= x
def c_ratio(x): return lambda pre, p0: sum(r[1] for r in pre) >= x * max(1, sum(not r[1] for r in pre))
CONDS = {"sin condición": lambda pre, p0: True}
for n in (5, 10, 20, 40): CONDS[f"{n}+ compras"] = c_compras(n)
for n in (5, 10, 20): CONDS[f"{n}+ compradores únicos"] = c_unicos(n)
for s_ in (2, 5, 10, 20): CONDS[f"SOL neto >= {s_}"] = c_neto(s_)
for x_ in (1.2, 1.5, 2, 3): CONDS[f"ya subió x{x_:g}"] = c_sube(x_)
for x_ in (2, 3): CONDS[f"compras >= {x_}x ventas"] = c_ratio(x_)
for a, b in (("10+ compradores únicos", "SOL neto >= 5"), ("10+ compradores únicos", "ya subió x1.5"), ("20+ compras", "compras >= 2x ventas"), ("SOL neto >= 10", "compras >= 3x ventas")):
    CONDS[f"{a} y {b}"] = (lambda A, B: lambda pre, p0: A(pre, p0) and B(pre, p0))(CONDS[a], CONDS[b])
SEGS = (3, 5, 10, 20, 30, 60, 120)
EXITS = [(tp, fl, tm) for tp in (1.2, 1.3, 1.5, 2) for fl in (.85, .75, .65) for tm in (30, 120, 600)]
toks = sorted(L, key=lambda m: L[m][0][0]); corte = L[toks[len(toks) // 2]][0][0]
filas = []
for s in SEGS:
    for cn, cf in CONDS.items():
        for ex in EXITS:
            ops = [r for r in (sim(L[m], s, cf, *ex) for m in toks) if r]
            a = [o for o in ops if o[1] < corte]; b = [o for o in ops if o[1] >= corte]
            if len(a) < 15 or len(b) < 15: continue
            filas.append(dict(k=(s, cn, ex), na=len(a), nb=len(b), sa=sum(20 * o[0] for o in a), sb=sum(20 * o[0] for o in b),
                              pa=100 * sum(o[0] > 0 for o in a) / len(a), pb=100 * sum(o[0] > 0 for o in b) / len(b), s3=sum(sorted(20 * o[0] for o in ops)[:-3]), ops=ops))
def cartera(ops, reinv=False):
    ops = sorted(ops, key=lambda o: o[1]); caja = 100.0; ab = []; pnl = 0; tom = 0
    for r, t0, t1 in ops:
        ab = [a for a in ab if a > t0]
        if len(ab) >= (int(caja // 20) if reinv else 5): continue
        caja += 20 * r; pnl += 20 * r; ab.append(t1); tom += 1
    return pnl, caja, tom
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
pr(f"SOLANA PRIMEROS SEGUNDOS (grabador, TODOS los lanzamientos con nacimiento visto: {len(L)}). Latencia {LAT:g} s, costos 6 %. Combinaciones con n>=15 por mitad: {len(filas)}")
pa = [f for f in filas if f["sa"] > 0]; pab = [f for f in pa if f["sb"] > 0]
pr(f"Positivas mitad 1: {len(pa)} | de esas positivas en mitad 2: {len(pab)} | positivas en mitad 2 entre todas: {100*sum(f['sb']>0 for f in filas)/max(1,len(filas)):.0f} %")
fx = lambda e: f"TP x{e[0]:g} / piso {int((e[1]-1)*100)} % / máx {e[2]} s"
pr("\nA) POSITIVAS EN LAS DOS MITADES (ordenadas por la peor mitad):")
for f in sorted(pab, key=lambda f: -min(f["sa"], f["sb"]))[:40]:
    s, cn, ex = f["k"]; c1 = cartera(f["ops"]); c2 = cartera(f["ops"], True)
    pr(f"   a los {s} s [{cn}] + [{fx(ex)}]: m1 n {f['na']} acierta {f['pa']:.0f} % {f['sa']:+.0f} | m2 n {f['nb']} acierta {f['pb']:.0f} % {f['sb']:+.0f} | sin top3 {f['s3']:+.0f} | cartera 100 {c1[0]:+.0f} ({c1[2]} tomadas) | reinvirtiendo caja {c2[1]:.0f}")
pr("\nB) MEJOR SALIDA POR (segundo, condición) elegida en mitad 1 -> mitad 2:")
best = {}
for f in filas:
    k = f["k"][:2]
    if k not in best or f["sa"] > best[k]["sa"]: best[k] = f
for k, f in sorted(best.items(), key=lambda kv: -kv[1]["sb"])[:30]:
    pr(f"   a los {k[0]} s [{k[1]}] {fx(f['k'][2])}: m1 {f['sa']:+.0f} ({f['na']}) | m2 {f['sb']:+.0f} ({f['nb']}, acierta {f['pb']:.0f} %)")
open(f"/home/user/desk-memecoins/datos/estudios/integral/solana_segundos{os.environ.get('SUF', '')}.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
