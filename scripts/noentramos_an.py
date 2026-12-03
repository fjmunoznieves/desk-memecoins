"""Integral 3-dic (6): TODOS los tokens vistos y no comprados (1.664), velas GT 1 min. Pico por cierre, hora del pico,
y qué captura cada salida, sobre todos (BASE sin filtro, rotulada) y por candidatos medibles al verlos.
Entrada = cierre del minuto siguiente a la detección (demora realista ~1 min; también se reporta demora 0 = apertura).
20 USD por entrada, 6 % costos; con tope: caja 100, máx 5 abiertas, 1 por token. Mitades por fecha y sin top3. Paper, estudio."""
import csv, json, gzip, glob, statistics as st, collections, datetime as dt, sys
S = {}
for r in sorted(csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t"), key=lambda r: int(r["ts"])):
    if r["estado"] == "medido": S.setdefault(r["direccion"], r)
num = lambda v: float(v) if v not in ("", None) else None
T = []; RAROS = []
for f in sorted(glob.glob("datos/estudios/noentramos/velas_*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        d = json.loads(l); r = S.get(d["tok"]); v = d["v"]
        if not r or len(v) < 3: continue
        # limpieza: vela aislada absurda (cierre >10x el anterior y el siguiente vuelve <0,2x) = error de dato GT
        lim = []; raro = 0
        for i, c in enumerate(v):
            if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: raro += 1; continue
            if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: raro += 1; continue  # última vela absurda (Rings x23 en la última)
            if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: raro += 1; continue  # hueco absurdo hacia abajo
            lim.append(c)
        v = lim
        ts = d["ts"]
        def entrada(demora):
            if demora == 0:
                c = [x for x in v if x[0] >= ts - 59]; return (c[0][0], c[0][1]) if c else (None, None)
            c = [x for x in v if x[0] >= ts + 60 * (demora - 1)]; return (c[0][0] + 60, c[0][4]) if c else (None, None)
        t0, p0 = entrada(1)
        if not p0: continue
        post = [x for x in v if x[0] >= t0]
        if not post: continue
        pc = max(post, key=lambda x: x[4]); ph = max(post, key=lambda x: x[2])
        mc = num(r["mc"]); liq = num(r["liq"])
        if pc[4] / p0 > 200 or ph[2] / p0 > 200: RAROS.append((r["simbolo"], d["tok"], round(pc[4] / p0))); continue
        cob = (post[-1][0] - t0) / 3600   # horas de velas tras la entrada (pool fijo de la detección: puede cortarse si migra)
        T.append(dict(cob=cob, viva=post[-1][4] / p0 >= 0.5, tok=d["tok"], sym=r["simbolo"], cad=r["cadena"], ts=ts, t0=t0, p0=p0, v=post, e0=entrada(0),
                      x_cierre=pc[4] / p0, x_mecha=ph[2] / p0, t_pico=(pc[0] - t0) / 60, fin=post[-1][4] / p0,
                      mc=mc, liq=liq, liq_mc=(liq / mc * 100 if mc and liq else None), v5=num(r["v5"]), bs5=num(r["bs5"]), c5=num(r["c5"]), c1=num(r["c1"]),
                      banda=r["banda"], fallos=r["fallos"] or "ninguno", hora_bog=(dt.datetime.fromtimestamp(ts, dt.UTC).hour - 5) % 24))
def salir(e, regla, t0=None, p0=None):
    t0 = t0 or e["t0"]; p0 = p0 or e["p0"]; mx = p0; mitad = None
    for c in e["v"]:
        if c[0] < t0: continue   # t0 = inicio de la vela siguiente a la de entrada: esa vela cuenta
        o, h, l, cl = c[1:5]; age = c[0] - t0
        if regla.startswith("tiempo"):
            if age >= float(regla[6:]) * 3600: return c[0], o / p0
            continue
        if regla.startswith("tpsl"):
            tp, sl = [float(x) for x in regla[4:].split("/")]
            if l <= p0 * (1 - sl): return c[0], min(o / p0, 1 - sl)
            if h >= p0 * (1 + tp): return c[0], max(o / p0, 1 + tp) if o >= p0 * (1 + tp) else 1 + tp
            continue
        tr = 0.30
        if regla.startswith("trail"): tr = int(regla[5:]) / 100
        if regla == "ancho" and age < 1800: nivel = p0 * 0.5 if mx < p0 * 1.5 else mx * 0.7
        else: nivel = mx * (1 - tr)
        if l <= nivel:
            px = min(o, nivel)
            return c[0], (0.5 * mitad + 0.5 * px / p0) if mitad else px / p0
        mx = max(mx, h)
        if regla == "parcial" and mitad is None and h >= 2 * p0: mitad = 2.0
    c = e["v"][-1]; r = c[4] / p0
    return c[0], (0.5 * mitad + 0.5 * r) if mitad else r
def usd(m): return 20 * m * 0.94 - 20
def sim(L, regla, tope):
    ops = sorted(((e["t0"],) + salir(e, regla) + (e,) for e in L), key=lambda x: x[0])
    if not tope: return [(o[3], usd(o[2])) for o in ops]
    caja = 100.0; ab = []; res = []
    for t0, t1, m, e in ops:
        for a in [a for a in ab if a[0] <= t0]: caja += 20 + a[1]; ab.remove(a)
        if len(ab) >= 5 or caja < 20: continue
        u = usd(m); caja -= 20; ab.append((t1, u)); res.append((e, u))
    return res
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
corte = sorted(e["ts"] for e in T)[len(T) // 2] if T else 0
p(f"Series cortadas: {sum(e['cob'] < 6 for e in T)} con menos de 6 h de velas, {sum(e['cob'] < 6 and e['viva'] for e in T)} de ellas aún vivas (>=0,5x) al cortarse. Con tope: si la caja baja de 20 USD queda quebrada (no recarga).")
p(f"Tokens con velas GT 1 min: {len(T)} de {len(S)} medidos por la sombra | excluidos por dato absurdo (>x200): {len(RAROS)} {RAROS}")
p("")
p("1) DISTRIBUCIÓN del máximo en 24 h desde la entrada (precio GT; cierre de vela vs mecha), cada token en un solo grupo")
B = [(0, 1, "nunca superó la entrada"), (1, 1.2, "0-20 %"), (1.2, 1.5, "20-50 %"), (1.5, 2, "50-100 %"), (2, 3, "x2-x3"), (3, 4, "x3-x4"), (4, 5, "x4-x5"), (5, 10, "x5-x10"), (10, 1e9, "x10+")]
for a, b, lab in B:
    p(f"  {lab:24s} por cierre {sum(1 for e in T if a <= e['x_cierre'] < b):5d}   por mecha {sum(1 for e in T if a <= e['x_mecha'] < b):5d}")
X2 = [e for e in T if e["x_cierre"] >= 2]
if X2:
    p(f"  x2 por cierre: {len(X2)} | minutos hasta el pico (mediana) {st.median(e['t_pico'] for e in X2):.0f} | pico después de 45 min: {sum(e['t_pico'] > 45 for e in X2)} | después de 3 h: {sum(e['t_pico'] > 180 for e in X2)} | cierre a 24 h mediana x{st.median(e['fin'] for e in X2):.2f}")
p("")
REG = ["trail30", "trail50", "parcial", "ancho", "tpsl1/0.3", "tpsl2/0.5", "tiempo6", "tiempo24"]
def bloque(lab, L):
    if len(L) < 15: return
    p(f"  {lab} (n {len(L)}, x2 por cierre {sum(e['x_cierre'] >= 2 for e in L)/len(L)*100:.0f} %)")
    for rg in REG:
        a = sim(L, rg, False); s = sum(u for e, u in a)
        top = {e["tok"] for e, u in sorted(a, key=lambda x: -x[1])[:3]}
        s3 = sum(u for e, u in a if e["tok"] not in top)
        top10 = {e["tok"] for e, u in sorted(a, key=lambda x: -x[1])[:10]}; s10 = sum(u for e, u in a if e["tok"] not in top10)
        m1 = sum(u for e, u in a if e["ts"] < corte); m2 = sum(u for e, u in a if e["ts"] >= corte)
        b = sim(L, rg, True); sb = sum(u for e, u in b)
        p(f"     {rg:10s} sin tope {s:+8.1f} USD | sin top3 {s3:+8.1f} | sin top10 {s10:+8.1f} | mediana {st.median(u for e, u in a):+5.2f} | m1 {m1:+8.1f} m2 {m2:+8.1f} | gana {sum(u > 0 for e, u in a)/len(a)*100:3.0f} % | con tope {sb:+7.1f} ({len(b)} entradas)")
p("2) QUÉ CAPTURA CADA SALIDA (entrada 1 min después de verlo, precio GT, 6 % costos)")
bloque("BASE sin filtro: todos los vistos y no comprados", T)
bloque("BASE con velas >= 20 h o ya muerto (sin series cortadas vivas)", [e for e in T if e["cob"] >= 20 or not e["viva"]])
bloque("Solo Solana", [e for e in T if e["cad"] == "solana"])
bloque("Solo BSC", [e for e in T if e["cad"] == "bsc"])
bloque("Solo Robinhood", [e for e in T if e["cad"] == "robinhood"])
bloque("liq/MC < 48 %", [e for e in T if e["liq_mc"] is not None and e["liq_mc"] < 48.5])
bloque("MC >= 91k", [e for e in T if e["mc"] and e["mc"] >= 91200])
bloque("subida 1 h >= 51 %", [e for e in T if e["c1"] is not None and e["c1"] >= 50.8])
bloque("liq/MC < 48 % y MC >= 91k", [e for e in T if e["liq_mc"] is not None and e["liq_mc"] < 48.5 and e["mc"] and e["mc"] >= 91200])
bloque("liq/MC < 48 % y subida 1 h >= 51 %", [e for e in T if e["liq_mc"] is not None and e["liq_mc"] < 48.5 and e["c1"] is not None and e["c1"] >= 50.8])
for b in ("A", "B", "C"): bloque(f"banda {b}", [e for e in T if e["banda"] == b])
p("")
p("3) LOS x10+ POR CIERRE (contrato, cadena, MC al verlo, filtro que lo frenó, pico y a qué hora)")
for e in sorted([e for e in T if e["x_cierre"] >= 10], key=lambda e: -e["x_cierre"]):
    p(f"- {e['sym']} | {e['tok']} | {e['cad']} | {dt.datetime.fromtimestamp(e['ts'], dt.UTC):%d-%b %H:%M} UTC | MC {e['mc'] and round(e['mc']/1e3)}k | filtros {e['fallos']} | x{e['x_cierre']:.1f} cierre (x{e['x_mecha']:.1f} mecha) a {e['t_pico']:.0f} min | https://dexscreener.com/{e['cad']}/{e['tok']}")
open("datos/estudios/integral/noentramos_gt_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
