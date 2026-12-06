"""5-dic: re-medición realista de las señales SEG (consenso A en vivo) de Solana. Datos: datos/estudios/seg_solana/velas*.jsonl.gz (scripts/seg_velas.py).
Entrada: apertura de la 1.ª vela de 1 min que empieza >= señal + 60 s (1-2 min de demora). Serie: velas 1 min (1000 min) y después velas 1 h hasta 7 días.
Salidas por CIERRE, llenado = min(cierre, apertura siguiente). Costos 6 %. Velas con volumen < 50 USD o > 5x / < 1/5 de ambos vecinos fuera.
Mitades por fecha, sin top3, cartera 100 USD (5 x 20) y reinvirtiendo (cupos = caja/20). Una entrada por token (la 1.ª señal). Paper."""
import glob, gzip, json, os, statistics as st
COST = float(os.environ.get("COST", .06))
D = {}
for fn in glob.glob("datos/estudios/seg_solana/velas*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            if d["tok"] not in D or d["ts"] < D[d["tok"]]["ts"]: D[d["tok"]] = d
    except (EOFError, OSError): pass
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
def sal(o, tp=None, fl=None, tr=None, tm=None):
    s = o["ser"]; e = o["ent"]; mx = e; t1 = s[0][0]
    for j, x in enumerate(s):
        c = x[4]; nx = s[j + 1][1] if j + 1 < len(s) else c; fill = min(c, nx)
        if tp and c >= tp * e: return tp - 1 - COST, x[0]
        if fl and c <= fl * e: return fill / e - 1 - COST, x[0]
        if tr and mx >= e * tr[0] and c <= mx * (1 - tr[1]): return fill / e - 1 - COST, x[0]
        if tm and x[0] - t1 >= tm * 3600: return fill / e - 1 - COST, x[0]
        mx = max(mx, c)
    return s[-1][4] / e - 1 - COST, s[-1][0]
def cartera(r, reinv=False):
    r = sorted(r); caja = 100.0; ab = []; pnl = 0; n = 0
    for t0, x, t1 in r:
        ab = [a for a in ab if a > t0]
        if len(ab) >= (max(1, int(caja // 20)) if reinv else 5): continue
        caja += 20 * x; pnl += 20 * x; ab.append(t1); n += 1
    return pnl, caja, n
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
OPS.sort(key=lambda o: o["ts"]); h = len(OPS) // 2
difs = [o["dif"] for o in OPS if o["dif"]]
pr(f"SEÑALES SEG SOLANA RE-MEDIDAS (velas 1 min + 1 h, entrada 1-2 min después): {len(OPS)} tokens (sin velas: {sin}). Entrada / precio de la señal: mediana x{st.median(difs):.2f}")
EX = {}
for tr in ((1, .3), (1, .4), (1, .5), (1.5, .3), (2, .3), (2, .4)):
    for fl in (None, .5, .65):
        EX[f"trailing {round(tr[1]*100)} % (activo desde x{tr[0]:g}){'' if fl is None else f' + piso {round((fl-1)*100)} %'}"] = dict(tr=tr, fl=fl)
for tp in (1.3, 1.5, 2, 3, 5):
    for fl in (None, .5, .65, .8):
        for tm in (24, 72, None):
            EX[f"TP x{tp:g}{'' if fl is None else f' / piso {round((fl-1)*100)} %'}{'' if tm is None else f' / máx {tm} h'}"] = dict(tp=tp, fl=fl, tm=tm)
res = []
for nm, kw in EX.items():
    r = [(o["ts"],) + sal(o, **kw) for o in OPS]
    x = [y[1] for y in r]; a = sum(20 * y for y in x[:h]); b = sum(20 * y for y in x[h:]); s3 = sum(sorted(20 * y for y in x)[:-3])
    c1 = cartera(r); c2 = cartera(r, True)
    res.append((min(a, b), nm, len(x), 100 * sum(y > 0 for y in x) / len(x), a, b, s3, c1, c2))
res.sort(reverse=True)
pr(f"Salidas probadas: {len(res)} | positivas en las dos mitades: {sum(z[4] > 0 and z[5] > 0 for z in res)} | y además sin top3 > 0: {sum(z[4] > 0 and z[5] > 0 and z[6] > 0 for z in res)}")
pr("\nTODAS LAS SALIDAS (ordenadas por la peor mitad, 20 USD por señal):")
for m, nm, n, p, a, b, s3, c1, c2 in res:
    pr(f"   {nm}: n {n} acierta {p:.0f} % | m1 {a:+.0f} m2 {b:+.0f} | sin top3 {s3:+.0f} | cartera 100: {c1[0]:+.0f} ({c1[2]} tomadas) | reinvirtiendo: caja {c2[1]:.0f}")
open(f"datos/estudios/integral/seg_solana{'_solo_minuto' if os.environ.get('SOLO_MIN') else ''}.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out[:30]))
