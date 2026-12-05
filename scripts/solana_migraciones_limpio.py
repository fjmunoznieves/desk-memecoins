"""5-dic: PRUEBA LIMPIA (sin sesgo de supervivencia) del piso 0,05-0,1M y de la migración. Universo = TODAS las migraciones pump.fun que vio
el grabador (no depende del escaneo). Velas GT 1 min del pool post-migración, 1000 min desde la migración (solana_migraciones_velas.py).
MC = cierre x 1e9. Entrada = apertura del minuto siguiente a la señal; salidas en cierres de 1 min, llenado min(cierre, apertura siguiente),
costos 6 %. Velas con volumen < 50 USD o > 5x / < 1/5 de ambos vecinos fuera. Mitades por fecha de migración, sin top3, cartera 100. Paper."""
import gzip, json, statistics as st, numpy as np, os
COST = float(os.environ.get("COST", .06))
L = []
for l in gzip.open("datos/estudios/solana_migraciones/velas.jsonl.gz", "rt"):
    try: d = json.loads(l)
    except ValueError: continue
    L.append(d)
def limpia(v):
    v = [x for x in v if x[5] >= 50 and x[4] > 0 and x[1] > 0]; o = []
    for i, x in enumerate(v):
        vec = [y[4] for y in (v[i - 1] if i else None, v[i + 1] if i + 1 < len(v) else None) if y]
        if vec and (max(x[4], x[1]) > 5 * max(vec) or x[4] < min(vec) / 5): continue
        o.append(x)
    return o
D = []
for d in L:
    if not (d["tok"].endswith("pump") or d.get("dex") == "pumpswap"): continue  # pump.fun (suministro 1e9)
    v = [x for x in limpia(d["v"]) if x[0] >= int(d["mig_ts"]) - 60]
    if len(v) < 3: continue
    D.append(dict(tok=d["tok"], t0=int(d["mig_ts"]), ts=np.array([x[0] for x in v]), o=np.array([x[1] for x in v]), c=np.array([x[4] for x in v]), vo=np.array([x[5] for x in v])))
D.sort(key=lambda d: d["t0"])
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
for d in D: d["mc"] = d["c"] * 1e9 / 1e6; d["mx"] = d["mc"].max()
pr(f"PRUEBA LIMPIA: migraciones pump.fun del grabador con velas: {len(D)} de {len(L)} (sin velas o sin volumen: {len(L) - len(D)}). Horizonte 1000 min desde la migración.")
pr(f"MC en la 1.ª vela: mediana {st.median(d['mc'][0] for d in D):.3f}M")
pr("\n1) ¿HASTA DÓNDE LLEGAN? (máximo cierre en 16 h, de TODAS las migraciones)")
NT = len(L)
pr(f"   (sobre las {NT} migraciones: las sin pool en GT o sin volumen cuentan como que no llegan)")
for e in (0.05, 0.07, 0.1, 0.2, 0.3, 0.5, 1, 2):
    pr(f"   >= {e:g}M: {sum(d['mx'] >= e for d in D)} ({100*sum(d['mx'] >= e for d in D)/NT:.0f} %)")
def sal(d, k, tp=None, fl=None, tr=None, tm=None):
    c, o, ts = d["c"], d["o"], d["ts"]
    if k + 1 >= len(c): return None
    e = o[k + 1]; mx = e
    for j in range(k + 1, len(c)):
        fill = min(c[j], o[j + 1] if j + 1 < len(o) else c[j])
        if tp and c[j] >= tp * e: return tp - 1 - COST, ts[k], ts[j]
        if fl and c[j] <= fl * e: return fill / e - 1 - COST, ts[k], ts[j]
        if tr and mx >= tr[0] * e and c[j] <= mx * (1 - tr[1]): return fill / e - 1 - COST, ts[k], ts[j]
        if tm and ts[j] - ts[k + 1] >= tm * 60: return fill / e - 1 - COST, ts[k], ts[j]
        mx = max(mx, c[j])
    return c[-1] / e - 1 - COST, ts[k], ts[-1]
def cartera(r):
    r = sorted(r, key=lambda x: x[1]); ab = []; pnl = 0
    for x, t0, t1 in r:
        ab = [a for a in ab if a > t0]
        if len(ab) >= 5: continue
        pnl += 20 * x; ab.append(t1)
    return pnl
EX = {}
for tp in (1.2, 1.3, 1.5, 2, 3):
    for fl in (.85, .8, .65, .5):
        for tm in (15, 60, None): EX[f"TP x{tp:g} / piso -{round((1-fl)*100)} %{'' if tm is None else f' / máx {tm} min'}"] = dict(tp=tp, fl=fl, tm=tm)
for a in (1.2, 1.5, 2):
    for t in (.2, .3, .5):
        for fl in (.8, .65, .5): EX[f"trailing {round(t*100)} % desde x{a:g} / piso -{round((1-fl)*100)} %"] = dict(tr=(a, t), fl=fl)
SEN = {}
for w in (1, 3, 5, 15, 30, 60): SEN[f"migración + {w} min"] = (lambda w: lambda d: next((k for k in range(len(d['ts'])) if d['ts'][k] >= d['t0'] + w * 60), None))(w)
for e in (0.05, 0.07, 0.1, 0.15, 0.2, 0.3, 0.5): SEN[f"cruza {e:g}M (2 cierres)"] = (lambda e: lambda d: next((k for k in range(1, len(d['mc'])) if d['mc'][k - 1] >= e and d['mc'][k] >= e and d['mc'][0] < e), None))(e)
# confirmación: cruza e y en los 15 min previos el volumen >= x % del MC (criterio de rejilla)
for e in (0.05, 0.1):
    for vv in (0.3, 1):
        def f(d, e=e, vv=vv):
            for k in range(1, len(d["mc"])):
                if d["mc"][0] < e and d["mc"][k - 1] >= e and d["mc"][k] >= e:
                    i = [j for j in range(k + 1) if d["ts"][k] - d["ts"][j] < 900]
                    return k if d["vo"][i].sum() >= vv * d["mc"][k] * 1e6 else None
            return None
        SEN[f"cruza {e:g}M + vol 15 min >= {round(vv*100)} % del MC"] = f
pr("\n2) ENTRADAS x SALIDAS (20 USD, costos %d %%): por señal, la mejor salida elegida en mitad 1 y su resultado en mitad 2; y cuántas combinaciones son positivas en las dos mitades" % round(COST * 100))
tot = 0; ambas = []; VEC = []
rng = np.random.default_rng(7)
for sn, sf in SEN.items():
    ks = [(d, sf(d)) for d in D]; ks = [(d, k) for d, k in ks if k is not None]
    if len(ks) < 20: pr(f"   {sn}: pocos (n {len(ks)})"); continue
    best = None
    for en, kw in EX.items():
        r = [s for d, k in ks for s in [sal(d, k, **kw)] if s]
        h = len(r) // 2; r.sort(key=lambda x: x[1])
        a = sum(20 * x[0] for x in r[:h]); b = sum(20 * x[0] for x in r[h:]); s3 = sum(sorted(20 * x[0] for x in r)[:-3]); tot += 1
        VEC.append((sn, en, np.array([20 * x[0] for x in r])))
        if a > 0 and b > 0: ambas.append((min(a, b), sn, en, len(r), a, b, s3, cartera(r), 100 * np.mean([x[0] > 0 for x in r])))
        if best is None or a > best[1]: best = (en, a, b, s3, len(r), 100 * np.mean([x[0] > 0 for x in r]), cartera(r))
    en, a, b, s3, n, p, cv = best
    pr(f"   {sn}: n {n} | mejor en m1: {en} | m1 {a:+.0f} -> m2 {b:+.0f} | acierta {p:.0f} % | sin top3 {s3:+.0f} | cartera 100 {cv:+.0f}")
pr(f"\n3) COMBINACIONES POSITIVAS EN LAS DOS MITADES: {len(ambas)} de {tot} (y además sin top3 > 0: {sum(x[6] > 0 for x in ambas)})")
for m, sn, en, n, a, b, s3, cv, p in sorted(ambas, reverse=True)[:25]:
    pr(f"   {sn} + {en}: n {n} acierta {p:.0f} % | m1 {a:+.0f} m2 {b:+.0f} | sin top3 {s3:+.0f} | cartera 100 {cv:+.0f}")
# 4) Fran 5-dic 15:59: con pocos días, mitades al azar repetidas (1.000 particiones de tokens) en vez de una sola por fecha
pr("\n4) MITADES AL AZAR (1.000 particiones): % de particiones en que la regla gana en las dos mitades, y además sin top3 (total) > 0")
P = []
for sn, en, x in VEC:
    if len(x) < 20: continue
    n = len(x); idx = np.argsort(rng.random((1000, n)), axis=1); h = n // 2
    a = x[idx[:, :h]].sum(1); b = x[idx[:, h:]].sum(1)
    P.append((100 * np.mean((a > 0) & (b > 0)), sn, en, n, x.sum(), np.sort(x)[:-3].sum()))
P.sort(reverse=True)
pr(f"   combinaciones con >= 50 % de particiones ganadoras en ambas mitades: {sum(p[0] >= 50 for p in P)} de {len(P)}; con >= 50 % y sin top3 > 0: {sum(p[0] >= 50 and p[5] > 0 for p in P)}")
for q, sn, en, n, t, s3 in P[:20]:
    pr(f"   {q:.0f} % | {sn} + {en}: n {n} | total {t:+.0f} | sin top3 {s3:+.0f}")
open(f"datos/estudios/integral/solana_migraciones_limpio{os.environ.get('SUF', '')}.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
