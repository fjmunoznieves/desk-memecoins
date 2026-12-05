"""Fran 5-dic 12:32 UTC: grupo objetivo = los que llegan a 1-4M; identificarlos mientras están en 0,1-1M (qué hace que sobrevivan y sigan).
Unidad: la PRIMERA foto del escaneo (universo_escaneos) tomada mientras el token estaba entre 0,1 y 1M (MC por vela 1 h a esa hora).
Rasgos: lo que el escaneo midió en esa foto + lo que muestran las velas hasta esa hora + datos fijos. Resultado: ¿llega a 1M+ sostenido DESPUÉS?
Mitades por fecha de la foto. Luego entrada en esa foto (apertura de la vela siguiente) con salidas que dejan correr. Paper, solo lectura."""
import numpy as np, collections, itertools
src = open("scripts/solana_grupos_mc.py").read(); exec(src[:src.index("out = []")])
U = {t["tok"]: t for t in T if not t["falso"] and t["edad"] is not None and t["edad"] <= 400}
COST = .06
def limpia(v):
    o = []
    for i, x in enumerate(v):
        vec = [y[4] for y in (v[i - 1] if i else None, v[i + 1] if i + 1 < len(v) else None) if y]
        if vec and (max(x[4], x[1]) > 5 * max(vec) or x[4] < min(vec) / 5): continue
        o.append(x)
    return o
F = []
for tok, rows in fotos.items():
    t = U.get(tok)
    if not t: continue
    v = limpia(t["v"]); sup = t["sup"]
    if len(v) < 3: continue
    ts = np.array([x[0] for x in v]); c = np.array([x[4] for x in v]); o = np.array([x[1] for x in v]); vo = np.array([x[5] for x in v]); mc = c * sup / 1e6
    sost = np.array([min(mc[i], mc[i + 1]) if vo[i] + vo[i + 1] >= 0.005 * min(mc[i], mc[i + 1]) * 1e6 else 0 for i in range(len(mc) - 1)] + [0])
    for r in sorted(rows, key=lambda r: int(r["ts"])):
        tf = int(r["ts"]); i = int(np.searchsorted(ts, tf, side="right")) - 1
        if i < 1 or i + 2 >= len(v) or tf - ts[i] > 2 * 3600: continue
        if not (0.1 <= mc[i] < 1): continue
        fut = sost[i + 1:]
        g = dict(tok=tok, sym=t["sym"], ts=tf, mc=mc[i], llega1=bool((fut >= 1).any()), llega2=bool((fut >= 2).any()), maxdesp=float(fut.max()) if len(fut) else 0,
                 edad=(ts[i] - ts[0]) / 3600, dd=1 - c[i] / c[:i + 1].max(), c6=c[i] / c[max(0, i - 6)] - 1, vol1=vo[i] / (mc[i] * 1e6), vol6=vo[max(0, i - 5):i + 1].sum() / (mc[i] * 1e6),
                 verdes6=int(sum(1 for j in range(max(0, i - 5), i + 1) if c[j] > o[j])),
                 holders=f(r["holders"]), hchg1h=f(r["hold_chg1h"]), hchg5m=f(r["hold_chg5m"]), netos=f(r["netos1h"]), organicos=f(r["organicos1h"]), traders=f(r["traders1h"]),
                 org=f(r["organic_score"]), top=f(r["top_holders"]), liqmc=(f(r["liq"]) or 0) / max(f(r["mc"]) or 1, 1), c1=f(r["c1"]), c5=f(r["c5"]), v5=f(r["v5"]), bs=f(r["bs"]),
                 web=t["web"], tw=t["tw"], pumpf=t["pumpf"], sinmint=t["mint"] and t["freeze"], hora=dt.datetime.fromtimestamp(tf, dt.timezone.utc).hour, i=i, ser=(ts, c, o), tope=3 * (t["mcmax"] or 0) * 1e6 / sup)  # tope: velas > 3x el pico sostenido son datos rotos (criterio; 5-dic WLFI/JINGWA daban x36.000)
        g["hold_por_100k"] = g["holders"] / (g["mc"] * 10) if g["holders"] else None
        g["netos_por_trader"] = g["netos"] / g["traders"] if g["netos"] is not None and g["traders"] else None
        F.append(g); break  # primera foto en el rango
F.sort(key=lambda g: g["ts"]); h = len(F) // 2; M1, M2 = F[:h], F[h:]
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
b = lambda X, k="llega1": 100 * sum(g[k] for g in X) / max(1, len(X))
pr(f"SOLANA 0,1-1M -> ¿llega a 1M+? Tokens vistos por el escaneo entre 0,1 y 1M: {len(F)} | llegan a 1M+ después {sum(g['llega1'] for g in F)} ({b(F):.1f} %) | a 2M+ {sum(g['llega2'] for g in F)} ({b(F,'llega2'):.1f} %)")
pr(f"Mitad 1 ({len(M1)}): {b(M1):.1f} % llegan | Mitad 2 ({len(M2)}): {b(M2):.1f} %")
RAS = [("mc", "MC al verlo (M)"), ("edad", "horas de vida"), ("dd", "caída desde su máximo"), ("c6", "subida últimas 6 h"), ("vol1", "volumen última hora / MC"), ("vol6", "volumen 6 h / MC"),
       ("verdes6", "velas verdes de 6"), ("holders", "holders"), ("hold_por_100k", "holders por cada 100k de MC"), ("hchg1h", "cambio holders 1 h"), ("hchg5m", "cambio holders 5 min"),
       ("netos", "compradores netos 1 h"), ("netos_por_trader", "netos / traders"), ("organicos", "orgánicos 1 h"), ("traders", "traders 1 h"), ("org", "puntaje orgánico"), ("top", "top holders %"),
       ("liqmc", "liquidez / MC"), ("c1", "cambio precio 1 h %"), ("c5", "cambio precio 5 min %"), ("v5", "volumen 5 min"), ("bs", "compras/ventas"), ("hora", "hora UTC")]
pr("\n1) CADA RASGO EN TERCILES: % que llega a 1M+ (mitad 1 | mitad 2) — base arriba")
TER = {}
for k, nm in RAS:
    vals = sorted(g[k] for g in F if g[k] is not None)
    if len(vals) < 60: continue
    q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]; TER[k] = (q1, q2); fila = []
    for lo, hi, tn in ((-1e18, q1, "bajo"), (q1, q2, "medio"), (q2, 1e18, "alto")):
        r = [(b([g for g in X if g[k] is not None and lo <= g[k] < hi]), len([g for g in X if g[k] is not None and lo <= g[k] < hi])) for X in (M1, M2)]
        fila.append(f"{tn} {r[0][0]:.0f}|{r[1][0]:.0f} % (n {r[0][1]}|{r[1][1]})")
    pr(f"   {nm} [{q1:.3g} / {q2:.3g}]: " + " ; ".join(fila))
for k, nm in (("web", "con web"), ("tw", "con twitter"), ("pumpf", "nacido en pump.fun"), ("sinmint", "sin mint/freeze")):
    r = [f"sí {b([g for g in X if g[k]]):.0f} % (n {sum(1 for g in X if g[k])}) / no {b([g for g in X if not g[k]]):.0f} % (n {sum(1 for g in X if not g[k])})" for X in (M1, M2)]
    pr(f"   {nm}: mitad 1 {r[0]} | mitad 2 {r[1]}")
# condiciones de un tercil y combinaciones de dos
conds = {}
for k, (q1, q2) in TER.items():
    nm = dict(RAS)[k]
    conds[f"{nm} bajo"] = (lambda k, q: lambda g: g[k] is not None and g[k] < q)(k, q1)
    conds[f"{nm} alto"] = (lambda k, q: lambda g: g[k] is not None and g[k] >= q)(k, q2)
    conds[f"{nm} no bajo"] = (lambda k, q: lambda g: g[k] is not None and g[k] >= q)(k, q1)
    conds[f"{nm} no alto"] = (lambda k, q: lambda g: g[k] is not None and g[k] < q)(k, q2)
for k in ("web", "tw", "pumpf"): conds[f"{k} sí"] = (lambda k: lambda g: bool(g[k]))(k); conds[f"{k} no"] = (lambda k: lambda g: not g[k])(k)
base1, base2 = b(M1), b(M2); res = []
for (a, fa), (bb, fb) in itertools.combinations(conds.items(), 2):
    if a.split(" ")[0] == bb.split(" ")[0]: continue
    X1 = [g for g in M1 if fa(g) and fb(g)]; X2 = [g for g in M2 if fa(g) and fb(g)]
    if len(X1) < 12 or len(X2) < 12: continue
    res.append((min(b(X1), b(X2)), a, bb, b(X1), len(X1), b(X2), len(X2)))
for nm, fa in conds.items():
    X1 = [g for g in M1 if fa(g)]; X2 = [g for g in M2 if fa(g)]
    if len(X1) >= 12 and len(X2) >= 12: res.append((min(b(X1), b(X2)), nm, "", b(X1), len(X1), b(X2), len(X2)))
res.sort(reverse=True)
pr(f"\n2) CONDICIONES (1 o 2 rasgos) QUE MÁS SUBEN LA PROBABILIDAD DE LLEGAR A 1M+ EN LAS DOS MITADES (probadas {len(res)}; base {base1:.0f} % / {base2:.0f} %):")
for m, a, bb, p1, n1, p2, n2 in res[:25]: pr(f"   {a}{' + ' + bb if bb else ''}: mitad 1 {p1:.0f} % (n {n1}) | mitad 2 {p2:.0f} % (n {n2})")
# simulación de las 10 mejores con salidas que dejan correr
def salida(g, tp, fl, trail=None):
    ts, c, o = g["ser"]; i = g["i"]; ent = o[i + 1]
    if not ent or ent <= 0: return None
    mx = 0
    for j in range(i + 1, len(c)):
        if c[j] > g["tope"]: continue
        p = c[j] / ent; mx = max(mx, p)
        if trail and mx >= trail[0] and p <= mx * (1 - trail[1]): return min(p, o[j + 1] / ent if j + 1 < len(o) else p) - 1 - COST
        if tp and p >= tp: return tp - 1 - COST
        if p <= fl: return min(p, o[j + 1] / ent if j + 1 < len(o) else p) - 1 - COST
    ok = [x for x in c[i + 1:] if x <= g["tope"]]
    return (ok[-1] if ok else ent) / ent - 1 - COST
EX = [("TP x2 / piso -35 %", 2, .65, None), ("TP x3 / piso -35 %", 3, .65, None), ("TP x5 / piso -50 %", 5, .5, None), ("TP x1,5 / piso -35 %", 1.5, .65, None),
      ("deja correr: tras x2, trailing 40 %; piso -50 %", None, .5, (2, .4)), ("deja correr: tras x1,5, trailing 30 %; piso -35 %", None, .65, (1.5, .3))]
pr("\n3) ENTRAR EN ESA FOTO CON LAS MEJORES CONDICIONES (apertura de la vela siguiente, costos 6 %, 20 USD):")
vistas = set()
for m, a, bb, *_ in [("", "todos", "", 0, 0, 0, 0)] + res[:12]:
    if (a, bb) in vistas: continue
    vistas.add((a, bb))
    X = F if a == "todos" else [g for g in F if conds[a](g) and (not bb or conds[bb](g))]
    for nm, tp, fl, tr in EX:
        rr = [(g["ts"], salida(g, tp, fl, tr)) for g in X]; rr = [x for x in rr if x[1] is not None]
        if len(rr) < 20: continue
        r = [x[1] for x in rr]; hh = len(r) // 2
        pr(f"   [{a}{' + ' + bb if bb else ''}] {nm}: n {len(r)} | acierta {100*sum(x>0 for x in r)/len(r):.0f} % | {sum(20*x for x in r):+.0f} USD (mitad1 {sum(20*x for x in r[:hh]):+.0f} / mitad2 {sum(20*x for x in r[hh:]):+.0f}) | sin top3 {sum(sorted(20*x for x in r)[:-3]):+.0f}")
pr("\n4) LOS QUE ESTANDO EN 0,1-1M LLEGARON A 2M+ (cómo se veían en esa foto):")
for g in sorted([g for g in F if g["llega2"]], key=lambda g: -g["maxdesp"]):
    pr(f"   {g['sym']} | solana | {g['tok']} | visto en {g['mc']:.2f}M a {g['edad']:.0f} h de vida -> {g['maxdesp']:.1f}M | holders {g['holders']} netos {g['netos']} traders {g['traders']} top {g['top']} liq/MC {g['liqmc']:.2f} c6 {g['c6']*100:+.0f} % | https://dexscreener.com/solana/{g['tok']}")
open("datos/estudios/integral/solana_supervivencia.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
# 5) Fran 12:33: cómo venía entre 0,05 y 0,1M (para descartar). Velas 1 min (curva + pool, gh/) cuando hay; si no, velas 1 h.
import glob, gzip, json
MIN = {}
for fn in glob.glob("datos/estudios/solana_hist/gh/velas_*.jsonl.gz") + glob.glob("datos/estudios/solana_hist/velas_*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            if d["tok"] in U and d["tok"].endswith("pump"):
                MIN[d["tok"]] = sorted(c for p in d.get("pools") or [] for c in (p.get("v") or []) if c[4] and c[4] > 0)
    except (EOFError, OSError): pass
def fase(v, sup, unidad):
    mc = [c[4] * sup / 1e6 for c in v]
    a = next((k for k, m in enumerate(mc) if m >= .05), None)
    b = next((k for k, m in enumerate(mc) if m >= .1), None)
    if a is None or b is None or b <= a: return None
    seg = mc[a:b + 1]; mx = seg[0]; dd = 0; caidas = 0; enc = False
    for m in seg:
        mx = max(mx, m); x = 1 - m / mx; dd = max(dd, x)
        if x >= .2 and not enc: caidas += 1; enc = True
        if x < .05: enc = False
    vol = sum(c[5] for c in v[a:b + 1])
    return dict(dur=(v[b][0] - v[a][0]) / unidad, dd=dd, caidas=caidas, vol=vol, velas=b - a + 1, verdes=sum(1 for c in v[a:b + 1] if c[4] >= c[1]) / (b - a + 1),
                antes=(v[a][0] - v[0][0]) / unidad)
for g in F:
    t = U[g["tok"]]; vm = MIN.get(g["tok"])
    g["f_min"] = fase(vm, 1e9, 60) if vm and len(vm) > 5 else None
    g["f_h"] = fase(limpia(t["v"]), t["sup"], 3600)
pr("\n5) CÓMO VENÍA ENTRE 0,05 Y 0,1M (antes de entrar al rango) — medianas, llegan a 1M+ vs no llegan:")
for clave, unidad, nm in (("f_min", "min", "velas 1 min"), ("f_h", "h", "velas 1 h")):
    X = [g for g in F if g[clave]]
    if len(X) < 30: pr(f"   {nm}: solo {len(X)} con datos"); continue
    S = [g for g in X if g["llega1"]]; N = [g for g in X if not g["llega1"]]
    m = lambda Y, k: med([g[clave][k] for g in Y])
    pr(f"   {nm} (n {len(X)}, llegan {len(S)}): tardó de 0,05 a 0,1M {m(S,'dur'):.0f} vs {m(N,'dur'):.0f} {unidad} | nacimiento->0,05M {m(S,'antes'):.0f} vs {m(N,'antes'):.0f} {unidad} | "
       f"caída máx en el tramo {100*m(S,'dd'):.0f} vs {100*m(N,'dd'):.0f} % | caídas de 20 %+ {m(S,'caidas'):.0f} vs {m(N,'caidas'):.0f} | volumen del tramo {m(S,'vol')/1e3:.0f}k vs {m(N,'vol')/1e3:.0f}k | % velas verdes {100*m(S,'verdes'):.0f} vs {100*m(N,'verdes'):.0f}")
    XX = sorted(X, key=lambda g: g["ts"]); hh = len(XX) // 2
    for k, knm in (("dur", "duración del tramo"), ("antes", "nacimiento->0,05M"), ("dd", "caída máx"), ("caidas", "caídas 20 %+"), ("vol", "volumen"), ("verdes", "% verdes")):
        vals = sorted(g[clave][k] for g in X); q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]; fila = []
        for lo, hi, tn in ((-1e18, q1, "bajo"), (q1, q2, "medio"), (q2, 1e18, "alto")):
            r = [(b([g for g in Y if lo <= g[clave][k] < hi]), len([g for g in Y if lo <= g[clave][k] < hi])) for Y in (XX[:hh], XX[hh:])]
            fila.append(f"{tn} {r[0][0]:.0f}|{r[1][0]:.0f} % (n {r[0][1]}|{r[1][1]})")
        pr(f"     {knm} [{q1:.3g} / {q2:.3g}]: " + " ; ".join(fila))
open("datos/estudios/integral/solana_supervivencia.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out[-20:]))
