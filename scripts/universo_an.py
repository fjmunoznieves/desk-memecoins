"""Integral 3-dic (7): punto de decisión de Fran. "La plata se hace en 100k->10M+, pero la decisión viene de antes".
Universo = primera vez que el escaneo vio cada token (universo_escaneos). Velas GT 15 min hasta +10 d (universo_velas).
Resultado = tramo de MC máximo alcanzado por CIERRE de vela (no mecha): 100-250k / 250-500k / 500k-1M / 1M+,
y si antes cayó -50 % desde el precio al verlo. MC proyectada = MC al verlo x (cierre / precio al verlo).
Entrada = apertura de la primera vela 15 min que empieza después de verlo (demora 0-15 min, sin elegir).
Umbrales de variables = terciles de los datos (no criterio). Mitades por fecha. Paper, solo estudio."""
import csv, json, gzip, glob, statistics as st, datetime as dt, collections
first = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["token"] and r["cadena"] in ("solana", "bsc", "robinhood"): first.setdefault(r["token"], r)
def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None
V = {}
for f in sorted(glob.glob("datos/estudios/universo/velas15_*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: d = json.loads(l)
            except ValueError: continue
            V[d["tok"]] = d
    except (EOFError, OSError): pass   # shard cortado: se usa lo legible
TR = [(1e6, "1M+"), (5e5, "500k-1M"), (2.5e5, "250-500k"), (1e5, "100-250k")]
R = []; D = []; RAROS = []   # D = 0-3 velas de 15 min en 10 días: pool sin actividad (rug o abandonado; liquidez hoy ~0)
for t, d in V.items():
    r = first.get(t); v = d["v"]; mc0 = num(r and r["mc"])
    if not r or not mc0: continue
    if len(v) < 4:
        if d["info"]: D.append(dict(tok=t, mc0=mc0, n=len(v)))
        continue
    ts = d["ts"]
    # limpieza: vela aislada absurda (>10x anterior y la siguiente <0,2x), última vela >10x, hueco <0,1x que vuelve >5x
    lim = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        lim.append(c)
    v = lim
    ref = [c for c in v if c[0] <= ts]           # vela que contiene el momento de verlo
    post = [c for c in v if c[0] > ts]
    if not ref or not post: continue
    pref = ref[-1][1]; p0 = post[0][1]          # precio al verlo (apertura de la vela en curso, sin mirar después) / entrada (apertura siguiente)
    if not pref or not p0 or not 0.5 <= p0 / pref <= 2: continue   # primera vela basura (0x2638f8 daba x102.585)
    mx = 0; tmx = None; muere = None; hit = {}
    for c in post:
        x = c[4] / pref
        if muere is None and x <= 0.5 and mx < 2: muere = (c[0] - ts) / 3600
        if x > mx: mx, tmx = x, (c[0] - ts) / 3600
        for lim_, lab in TR:
            if mc0 * x >= lim_ and lab not in hit: hit[lab] = (c[0] - ts) / 3600
    mcmax = mc0 * mx
    if mx > 200: RAROS.append((r["sym"], t, round(mx))); continue   # dato absurdo GT (ERGO x26.872, 币安数字人生 x49M)
    tramo = next((lab for lim_, lab in TR if mcmax >= lim_), "<100k")
    R.append(dict(tok=t, sym=r["sym"], cad=r["cadena"], ts=ts, mc0=mc0, mcmax=mcmax, x=mx, t_pico=tmx, tramo=tramo, hit=hit,
                  muere_antes=(muere is not None), cob=(post[-1][0] - ts) / 86400, p0=p0, pref=pref, v=post,
                  edad=num(r["edad_h"]), liq=num(r["liq"]), v5=num(r["v5"]), c5=num(r["c5"]), c1=num(r["c1"]), bs=num(r["bs"]),
                  holders=num(r["holders"]), hchg1h=num(r["hold_chg1h"]), netos1h=num(r["netos1h"]), org=num(r["organic_score"]),
                  top=num(r["top_holders"]), fuente=r["fuente"].split("?")[0].split("/")[-1], banda=r["banda"], fallos=r["fallos"] or "ninguno"))
for e in R: e["liq_mc"] = e["liq"] / e["mc0"] * 100 if e["liq"] and e["mc0"] else None
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
corte = sorted(e["ts"] for e in R)[len(R) // 2] if R else 0
p(f"Series de menos de 1 día (cuentan como 'no llegó' si no llegaron antes): {sum(e['cob'] < 1 for e in R)}")
p(f"Tokens con velas 15 min legibles: {len(R)} de {len(first)} vistos | descargados: {len(V)} | sin actividad (0-3 velas en 10 d, rug o abandonado): {len(D)} | excluidos por dato absurdo >x200: {RAROS}")
p("")
GR = [(0, 5e3, "<5k"), (5e3, 1e4, "5-10k"), (1e4, 3e4, "10-30k"), (3e4, 5e4, "30-50k"), (5e4, 1e5, "50-100k"), (1e5, 2.5e5, "100-250k"), (2.5e5, 1e6, "250k-1M"), (1e6, 1e13, "1M+")]
p("1) POR MC AL VERLO: a qué tramo llegó después (por cierre, hasta 10 d) y cuántos cayeron -50 % antes de hacer x2")
p("   (los % son sobre los legibles; la última columna agrega los sin actividad y recalcula 250k+ sobre el total)")
p("   MC al verlo | n | x2+ | llegó 100k+ | 250k+ | 500k+ | 1M+ | -50 % primero | horas hasta 1M (mediana)")
for a, b, lab in GR:
    L = [e for e in R if a <= e["mc0"] < b]
    if not L: continue
    n = len(L); f = lambda c: f"{sum(c(e) for e in L):5d} ({sum(c(e) for e in L)/n*100:4.1f} %)"
    t1m = [e["hit"]["1M+"] for e in L if "1M+" in e["hit"]]
    p(f"   {lab:9s} {n:5d} | {f(lambda e: e['x'] >= 2)} | {f(lambda e: e['mcmax'] >= 1e5)} | {f(lambda e: e['mcmax'] >= 2.5e5)} | {f(lambda e: e['mcmax'] >= 5e5)} | {f(lambda e: e['mcmax'] >= 1e6)} | {f(lambda e: e['muere_antes'])} | {(f'{st.median(t1m):.1f}') if t1m else '-'} | sin actividad {sum(1 for x in D if a <= x['mc0'] < b)} -> 250k+ sobre total {sum(e['mcmax'] >= 2.5e5 for e in L)/(n + sum(1 for x in D if a <= x['mc0'] < b))*100:.1f} %")
p("")
def trail(e, tr, modo):
    mx = e["p0"]
    for c in e["v"]:   # incluye la vela de entrada (entrada = su apertura)
        o, h, l, cl = c[1:5]; niv = mx * (1 - tr)
        if l <= niv: return (min(o, niv) if modo == "nivel" else min(o, cl, niv)) / e["p0"]
        mx = max(mx, h)
    return e["v"][-1][4] / e["p0"]
usd = lambda m: 20 * m * 0.94 - 20
def captura(lab, L):
    if len(L) < 15: return
    p(f"  {lab} (n {len(L)})")
    for tr in (0.3, 0.5):
        for modo in ("nivel", "cierre"):
            a = sorted(((e, usd(trail(e, tr, modo))) for e in L), key=lambda x: -x[1]); s = sum(u for e, u in a)
            p(f"     trail{int(tr*100)} venta al {'nivel del stop (optimista)' if modo == 'nivel' else 'cierre de la vela que rompe (pesimista)'}: {s:+8.1f} USD | sin top3 {sum(u for e, u in a[3:]):+8.1f} | sin top10 {sum(u for e, u in a[10:]):+8.1f} | m1 {sum(u for e, u in a if e['ts'] < corte):+8.1f} m2 {sum(u for e, u in a if e['ts'] >= corte):+8.1f} | gana {sum(u > 0 for e, u in a)/len(a)*100:3.0f} %")
p("2) CAPTURA SI SE COMPRA AL VERLO (BASE sin filtro dentro de cada grupo; 20 USD, 6 % costos, sin tope; velas 15 min)")
for a, b, lab in GR: captura(f"BASE sin filtro MC al verlo {lab}", [e for e in R if a <= e["mc0"] < b])
p("")
p("3) GRUPO DE DECISIÓN 50-100k (y 30-50k aparte): qué tenían al verlos los que llegaron a 250k+ / 1M+ vs el resto")
FEAT = [("edad_h", "edad"), ("liq/MC %", "liq_mc"), ("vol 5 min", "v5"), ("cambio 5 min %", "c5"), ("cambio 1 h %", "c1"), ("compras/ventas", "bs"),
        ("holders", "holders"), ("holders cambio 1 h %", "hchg1h"), ("netos 1 h", "netos1h"), ("organic score", "org"), ("top holders %", "top")]
for a, b, lab in ((5e4, 1e5, "50-100k"), (3e4, 5e4, "30-50k")):
    L = [e for e in R if a <= e["mc0"] < b]
    if len(L) < 30: continue
    base250 = sum(e["mcmax"] >= 2.5e5 for e in L) / len(L) * 100; base1m = sum(e["mcmax"] >= 1e6 for e in L) / len(L) * 100
    p(f"  {lab}: n {len(L)} | llega 250k+ {base250:.1f} % | 1M+ {base1m:.1f} % | -50 % primero {sum(e['muere_antes'] for e in L)/len(L)*100:.0f} %")
    for nom, k in FEAT:
        X = sorted(e[k] for e in L if e[k] is not None)
        if len(X) < 30: p(f"     {nom}: sin datos suficientes ({len(X)})"); continue
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        partes = []
        for sel, nm in ((lambda x: x < q1, f"<{q1:.4g}"), (lambda x: q1 <= x < q2, f"{q1:.4g}-{q2:.4g}"), (lambda x: x >= q2, f">={q2:.4g}")):
            S = [e for e in L if e[k] is not None and sel(e[k])]
            if not S: continue
            m1 = [e for e in S if e["ts"] < corte]; m2 = [e for e in S if e["ts"] >= corte]
            pc = lambda Z, c: (sum(c(e) for e in Z) / len(Z) * 100) if Z else float("nan")
            partes.append(f"{nm}: n {len(S)} 250k+ {pc(S, lambda e: e['mcmax'] >= 2.5e5):.0f} % (m1 {pc(m1, lambda e: e['mcmax'] >= 2.5e5):.0f}/m2 {pc(m2, lambda e: e['mcmax'] >= 2.5e5):.0f}) 1M+ {pc(S, lambda e: e['mcmax'] >= 1e6):.0f} % muere {pc(S, lambda e: e['muere_antes']):.0f} %")
        p(f"     {nom} (terciles) | " + " | ".join(partes))
    for k, nom in (("cad", "cadena"), ("fuente", "fuente del escaneo"), ("banda", "banda")):
        c = collections.Counter(e[k] for e in L)
        p(f"     {nom} | " + " | ".join(f"{v}: n {n} 250k+ {sum(e['mcmax'] >= 2.5e5 for e in L if e[k] == v)/n*100:.0f} % 1M+ {sum(e['mcmax'] >= 1e6 for e in L if e[k] == v)/n*100:.0f} %" for v, n in c.most_common(6) if n >= 15))
p("")
p("4) LOS QUE LLEGARON A 1M+ VISTOS ENTRE 30k Y 100k (contrato, cadena, MC al verlo, tope por cierre, horas hasta 1M)")
for e in sorted([e for e in R if 3e4 <= e["mc0"] < 1e5 and e["mcmax"] >= 1e6], key=lambda e: -e["mcmax"]):
    p(f"- {e['sym']} | {e['tok']} | {e['cad']} | {dt.datetime.fromtimestamp(e['ts'], dt.UTC):%d-%b %H:%M} UTC | MC {e['mc0']/1e3:.0f}k -> {e['mcmax']/1e6:.2f}M | 1M a {e['hit']['1M+']:.1f} h | filtros {e['fallos']} | https://dexscreener.com/{e['cad']}/{e['tok']}")
open("datos/estudios/integral/universo_decision_3dic.txt", "w").write("\n".join(out) + "\n")
json.dump([{k: e[k] for k in e if k != "v"} for e in R], open("datos/estudios/integral/universo_decision.json", "w"))
print("\n".join(out))
