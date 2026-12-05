"""Fran 5-dic 12:59 UTC: re-evaluar minuto a minuto los grupos por MC máximo (<0,1 / 0,1-0,5 / 0,5-1 / 1-2 / 2-4 / 4M+)
y 12:33 UTC: cómo venía entre 0,05 y 0,1M para descartar. Datos: velas GT de 1 min desde que nace cada pool (curva pump-fun + pool
principal, 1000 min c/u: datos/estudios/solana_hist/gh/ + velas_00) y grupo = pico sostenido en velas de 1 h (solana_grupos_mc.py).
1) Ruta por grupo: % que cruza cada escalón (2 cierres seguidos) y minutos entre escalones.
2) Rasgos AL CRUZAR 0,05M y 0,1M (solo lo que se sabía en ese minuto) por grupo; terciles -> % que llega a 1M (pico sostenido), por mitades.
3) Entrar al cruzar el escalón (apertura del minuto siguiente), salidas en cierres de 1 min con llenado min(cierre, apertura siguiente),
   costos 6 %. Todos y 'visto antes' (el escaneo ya lo había visto: sin sesgo de supervivencia). Mitades, sin top3, cartera 100. Paper."""
import gzip, glob, json, statistics as st, numpy as np
src = open("scripts/solana_grupos_mc.py").read(); exec(src[:src.index("out = []")])
COST = .06
M = {}
for fn in glob.glob("datos/estudios/solana_hist/gh/*.jsonl.gz") + glob.glob("datos/estudios/solana_hist/velas_*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            v = sorted({tuple(c) for p in d.get("pools") or [] for c in (p.get("v") or [])})
            if len(v) > len(M.get(d["tok"], [])): M[d["tok"]] = v
    except Exception: pass
def limpia(v):
    v = [x for x in v if x[4] > 0 and x[1] > 0]; o = []
    for i, x in enumerate(v):
        vec = [y[4] for y in (v[i - 1] if i else None, v[i + 1] if i + 1 < len(v) else None) if y]
        if vec and (max(x[4], x[1]) > 5 * max(vec) or x[4] < min(vec) / 5): continue
        o.append(x)
    return o
GR = [("<0,1M", 0, .1), ("0,1-0,5M", .1, .5), ("0,5-1M", .5, 1), ("1-2M", 1, 2), ("2-4M", 2, 4), ("4M+", 4, 1e9)]
grupo = lambda m: next(g for g, a, b in GR if a <= m < b)
E = [0.03, 0.05, 0.07, 0.1, 0.15, 0.2, 0.3, 0.5, 0.8, 1]
D = []
for t in T:
    if t["falso"] or t["mcmax"] is None or (t["edad"] or 0) >= 400 or t["tok"] not in M: continue
    sup = t["sup"]
    if not sup: continue
    tope = 3 * t["mcmax"] * 1e6 / sup  # velas > 3x el pico sostenido = datos rotos (criterio, igual que supervivencia)
    v = [x for x in limpia(M[t["tok"]]) if x[4] <= tope and x[1] <= tope]
    if len(v) < 20: continue
    ts = np.array([x[0] for x in v]); c = np.array([x[4] for x in v]); o = np.array([x[1] for x in v]); vo = np.array([x[5] for x in v])
    mc = c * sup / 1e6
    cruce = {}
    for e in E:
        k = next((k for k in range(1, len(mc)) if mc[k - 1] >= e and mc[k] >= e), None)
        if k is not None: cruce[e] = k
    D.append(dict(tok=t["tok"], sym=t["sym"], g=grupo(t["mcmax"]), mcmax=t["mcmax"], vt=t["vt"], ts=ts, c=c, o=o, vo=vo, mc=mc, cr=cruce, sup=sup))
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
pr(f"SOLANA GRUPOS MINUTO A MINUTO: {len(D)} tokens de la ventana con velas de 1 min (sin falsos ni viejos).")
pr("Grupo = pico sostenido en velas de 1 h (toda la vida). Velas de 1 min: primeras ~16 h de cada pool.\n")
pr(f"   OJO: tokens cuya 1.ª vela de 1 min ya está en >= 0,1M (GT no guarda la curva o el pool nació arriba): {sum(d['mc'][0] >= .1 for d in D)}; de ellos 1M+: {sum(d['mc'][0] >= .1 and d['mcmax'] >= 1 for d in D)} de {sum(d['mcmax'] >= 1 for d in D)}")
pr("1) RUTA POR GRUPO: % que cruza cada escalón (2 cierres seguidos) y mediana de minutos desde la 1.ª vela")
for g, a, b in GR:
    X = [d for d in D if d["g"] == g]
    if not X: continue
    fila = []
    for e in E:
        Y = [d for d in X if e in d["cr"]]
        if Y: fila.append(f"{e:g}M {100*len(Y)/len(X):.0f} % ({st.median((d['ts'][d['cr'][e]] - d['ts'][0]) / 60 for d in Y):.0f} min)")
    pr(f"   {g} (n {len(X)}): " + " | ".join(fila))
def rasgos(d, k):
    ts, c, vo, mc = d["ts"], d["c"], d["vo"], d["mc"]
    w = lambda m: [i for i in range(k + 1) if ts[k] - ts[i] < m * 60]
    i5, i15, i60 = w(5), w(15), w(60)
    return dict(minutos=(ts[k] - ts[0]) / 60, vol5=vo[i5].sum() / (mc[k] * 1e6), vol15=vo[i15].sum() / (mc[k] * 1e6), vol60=vo[i60].sum() / (mc[k] * 1e6),
                sube15=c[k] / c[i15[0]] - 1, sube60=c[k] / c[i60[0]] - 1, caida_max=1 - c[k] / c[:k + 1].max(),
                verdes10=float(np.mean([c[i] >= c[i - 1] for i in range(max(1, k - 9), k + 1)])), velas_vol=float(np.mean(vo[i15] > 0)),
                dd_previo=max(1 - c[j] / c[:j + 1].max() for j in range(k + 1)))
for e in (0.05, 0.1):
    pr(f"\n2) RASGOS AL CRUZAR {e:g}M (mediana por grupo) y TERCILES -> % que llega a 1M+ (mitad 1 / mitad 2 por fecha)")
    X = [d for d in D if e in d["cr"] and d["mcmax"] >= e and d["cr"][e] >= 15]  # al menos 15 velas antes del cruce (si no, no hay historia que mirar)
    pr(f"   (con >= 15 velas antes del cruce: {len(X)}; sin historia: {sum(1 for d in D if e in d['cr'] and d['cr'][e] < 15)}, de ellos 1M+: {sum(1 for d in D if e in d['cr'] and d['cr'][e] < 15 and d['mcmax'] >= 1)})")
    for d in X: d["r"] = rasgos(d, d["cr"][e]); d["tc"] = d["ts"][d["cr"][e]]
    if len(X) < 30: pr(f"   pocos (n {len(X)})"); continue
    ks = list(X[0]["r"])
    pr("   grupo (n) | " + " | ".join(ks))
    for g, a, b in GR:
        Y = [d for d in X if d["g"] == g]
        if Y: pr(f"   {g} ({len(Y)}) | " + " | ".join(f"{st.median(d['r'][k] for d in Y):.2f}" for k in ks))
    X.sort(key=lambda d: d["tc"]); h = len(X) // 2
    base1 = 100 * np.mean([d["mcmax"] >= 1 for d in X[:h]]); base2 = 100 * np.mean([d["mcmax"] >= 1 for d in X[h:]])
    pr(f"   base: llegan a 1M+ {base1:.0f} % / {base2:.0f} % (n {len(X)})")
    for k in ks:
        q = np.quantile([d["r"][k] for d in X[:h]], [1/3, 2/3])
        celdas = []
        for nm, f in (("bajo", lambda x: x < q[0]), ("medio", lambda x: q[0] <= x < q[1]), ("alto", lambda x: x >= q[1])):
            a1 = [d for d in X[:h] if f(d["r"][k])]; a2 = [d for d in X[h:] if f(d["r"][k])]
            p1 = 100 * np.mean([d["mcmax"] >= 1 for d in a1]) if a1 else 0; p2 = 100 * np.mean([d["mcmax"] >= 1 for d in a2]) if a2 else 0
            m1 = 100 * np.mean([d["mcmax"] < .1 for d in a1]) if a1 else 0; m2 = 100 * np.mean([d["mcmax"] < .1 for d in a2]) if a2 else 0
            celdas.append(f"{nm} <{q[0]:.2g}|{q[1]:.2g}> 1M+ {p1:.0f}/{p2:.0f} %, muere<0,1M {m1:.0f}/{m2:.0f} % (n {len(a1)}/{len(a2)})" if nm == "bajo" else f"{nm} 1M+ {p1:.0f}/{p2:.0f} %, muere {m1:.0f}/{m2:.0f} % (n {len(a1)}/{len(a2)})")
        pr(f"   {k}: " + " || ".join(celdas))
def sal(d, k, tp=None, fl=None, tr=None, tm=None):
    c, o, ts = d["c"], d["o"], d["ts"]
    if k + 1 >= len(c): return None
    e = o[k + 1]; mx = e
    for j in range(k + 1, len(c)):
        fill = min(c[j], o[j + 1] if j + 1 < len(o) else c[j])
        if tp and c[j] >= tp * e: return tp - 1 - COST, ts[j]
        if fl and c[j] <= fl * e: return fill / e - 1 - COST, ts[j]
        if tr and mx >= tr[0] * e and c[j] <= mx * (1 - tr[1]): return fill / e - 1 - COST, ts[j]
        if tm and ts[j] - ts[k + 1] >= tm * 60: return fill / e - 1 - COST, ts[j]
        mx = max(mx, c[j])
    return c[-1] / e - 1 - COST, ts[-1]
def cartera(r):
    r = sorted(r); ab = []; pnl = 0
    for t0, x, t1 in r:
        ab = [a for a in ab if a > t0]
        if len(ab) >= 5: continue
        pnl += 20 * x; ab.append(t1)
    return pnl
EX = {f"TP x{tp:g} / piso -{round((1-fl)*100)} %": dict(tp=tp, fl=fl) for tp in (1.3, 1.5, 2, 3) for fl in (.8, .65, .5)}
EX.update({f"trailing {round(tr*100)} % desde x{a:g} / piso -{round((1-fl)*100)} %": dict(tr=(a, tr), fl=fl) for a in (1.3, 2) for tr in (.3, .5) for fl in (.65, .5)})
pr("\n3) ENTRAR AL CRUZAR EL ESCALÓN (apertura minuto siguiente, costos 6 %, 20 USD): mejor salida elegida en mitad 1 -> mitad 2")
for e in (0.03, 0.05, 0.07, 0.1, 0.2, 0.3, 0.5):
    for solo_visto in (False, True):
        X = [d for d in D if e in d["cr"] and (not solo_visto or d["vt"] <= d["ts"][d["cr"][e]])]
        X.sort(key=lambda d: d["ts"][d["cr"][e]]); h = len(X) // 2
        if h < 10: pr(f"   {e:g}M {'visto antes' if solo_visto else 'todos'}: pocos (n {len(X)})"); continue
        best = None
        for nm, kw in EX.items():
            r = [(d["ts"][d["cr"][e]],) + s for d in X for s in [sal(d, d["cr"][e], **kw)] if s]
            a = sum(20 * x[1] for x in r[:h]); b = sum(20 * x[1] for x in r[h:])
            if best is None or a > best[1]: best = (nm, a, b, r)
        nm, a, b, r = best; xs = sorted(20 * x[1] for x in r)
        pr(f"   {e:g}M {'visto antes' if solo_visto else 'todos (sesgo: el escaneo pudo verlo después)'}: n {len(r)} | {nm}: m1 {a:+.0f} -> m2 {b:+.0f} | acierta {100*np.mean([x[1] > 0 for x in r]):.0f} % | sin top3 {sum(xs[:-3]):+.0f} | cartera 100 {cartera(r):+.0f}")
open("datos/estudios/integral/solana_grupos_minuto.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
