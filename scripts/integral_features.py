"""Integral 3-dic (features): qué tenían AL VERLOS los tokens que luego subieron vs los que no. Sin mirar al futuro:
solo filas de universo_escaneos con ts <= avistamiento + 120 s. Umbrales = terciles de los datos (nunca a mano).
W = x2 por cierre en 24 h; W2 = toca x2 por cierre antes de caer -50 % por cierre. Mitades por fecha (mediana ts).
Captura: entrada p0, trail30 velas 1 min, 20 USD, 6 % costos, sin tope, dos rellenos. Paper, estudio."""
import runpy, io, contextlib, csv, bisect, collections, statistics as st
with contextlib.redirect_stdout(io.StringIO()):
    G = runpy.run_path("scripts/noentramos_an.py")
T = G["T"]
def num(v):
    try: return float(v)
    except (TypeError, ValueError): return None
# --- escaneos por token
SC = collections.defaultdict(list)
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if not r["ts"]: continue
    SC[r["token"]].append(r)
for k in SC: SC[k].sort(key=lambda r: int(r["ts"]))
def w2(e):
    for c in e["v"]:
        if c[4] >= 2 * e["p0"]: return 1
        if c[4] <= 0.5 * e["p0"]: return 0
    return 0
for e in T:
    e["W"] = int(e["x_cierre"] >= 2); e["W2"] = w2(e)
    rows = [r for r in SC.get(e["tok"], []) if int(r["ts"]) <= e["ts"] + 120]
    f = {}
    f["mc"] = e["mc"]; f["liq_mc"] = e["liq_mc"]; f["c1"] = e["c1"]; f["c5"] = e["c5"]; f["bs5"] = e["bs5"]
    f["v5_mc"] = e["v5"] / e["mc"] * 100 if e["v5"] is not None and e["mc"] else None
    if rows:
        a = rows[-1]; p = rows[0]
        f["edad_h"] = num(a["edad_h"])
        for k in ("holders", "hold_chg1h", "hold_chg5m", "netos1h", "organicos1h", "traders1h", "organic_score", "top_holders"):
            f[k] = num(a[k])
        f["org_trad"] = f["organicos1h"] / f["traders1h"] if f["organicos1h"] is not None and f["traders1h"] else None
        f["netos_hold"] = f["netos1h"] / f["holders"] * 100 if f["netos1h"] is not None and f["holders"] else None
        prev = sorted({int(r["ts"]) for r in rows if int(r["ts"]) < e["ts"] - 120})
        f["n_previos"] = len(prev)
        f["h_desde_1a"] = (e["ts"] - int(p["ts"])) / 3600
        m0, m1 = num(p["mc"]), num(a["mc"])
        f["mc_vs_1a"] = (m1 / m0 - 1) * 100 if m0 and m1 and len(rows) > 1 else None
        h0 = next((num(r["holders"]) for r in rows if r["holders"]), None)
        f["hold_vs_1a"] = (f["holders"] / h0 - 1) * 100 if h0 and f["holders"] and len(rows) > 1 else None
    e["f"] = f
FEATS = ["mc", "liq_mc", "c1", "c5", "bs5", "v5_mc", "edad_h", "holders", "hold_chg1h", "hold_chg5m", "netos1h", "organicos1h",
         "traders1h", "organic_score", "top_holders", "org_trad", "netos_hold", "n_previos", "h_desde_1a", "mc_vs_1a", "hold_vs_1a"]
corte = sorted(e["ts"] for e in T)[len(T) // 2]
out = []; P = lambda *a: out.append(" ".join(str(x) for x in a))
def q3(vals):
    s = sorted(vals); return s[len(s) // 3], s[2 * len(s) // 3]
def grupo(e, k, c):
    x = e["f"].get(k)
    if x is None: return None
    return 0 if x < c[0] else (1 if x < c[1] else 2) if c[0] < c[1] else (0 if x <= c[0] else 2)
def st_(L):
    n = len(L); return (n, sum(e["W"] for e in L) / n * 100 if n else 0, sum(e["W2"] for e in L) / n * 100 if n else 0)
def fmt(L):
    n, a, b = st_(L); return f"n {n:4d} W {a:4.0f}% W2 {b:4.0f}%" + (" *débil" if n < 30 else "")
P(f"Tokens {len(T)} | W (x2 cierre) {sum(e['W'] for e in T)} | W2 (x2 antes de -50 %) {sum(e['W2'] for e in T)} | corte mitades ts {corte}")
P("BASE sin filtro: " + fmt(T) + " | m1 " + fmt([e for e in T if e['ts'] < corte]) + " | m2 " + fmt([e for e in T if e['ts'] >= corte]))
P("Cobertura (tokens con dato al verlos): " + ", ".join(f"{k} {sum(e['f'].get(k) is not None for e in T)}" for k in FEATS))
P("  holders por cadena: " + ", ".join(f"{c} {sum(e['f'].get('holders') is not None for e in T if e['cad']==c)}/{sum(e['cad']==c for e in T)}" for c in ("solana", "bsc", "robinhood")))
P("")
SUBS = [("todos", lambda e: True), ("solana", lambda e: e["cad"] == "solana"), ("bsc", lambda e: e["cad"] == "bsc"),
        ("MC 50-100k", lambda e: e["mc"] and 50e3 <= e["mc"] < 100e3), ("MC 30-50k", lambda e: e["mc"] and 30e3 <= e["mc"] < 50e3)]
RANK = []
P("1) TERCILES por feature (T1 bajo / T2 / T3 alto; umbrales = terciles de todos con dato). Diferencia = T3 - T1 en % W.")
for k in FEATS:
    vals = [e["f"][k] for e in T if e["f"].get(k) is not None]
    if len(vals) < 60: continue
    c = q3(vals)
    P(f"\n== {k} (n con dato {len(vals)}) cortes {c[0]:.4g} / {c[1]:.4g}")
    difs = {}
    for lab, fn in SUBS:
        L = [e for e in T if fn(e) and grupo(e, k, c) is not None]
        if len(L) < 30: P(f"  [{lab}] n {len(L)} insuficiente"); continue
        for mh, fm in (("total", lambda e: True), ("m1", lambda e: e["ts"] < corte), ("m2", lambda e: e["ts"] >= corte)):
            gs = [[e for e in L if fm(e) and grupo(e, k, c) == g] for g in (0, 1, 2)]
            if not gs[0] or not gs[2]: continue
            d = st_(gs[2])[1] - st_(gs[0])[1]; d2 = st_(gs[2])[2] - st_(gs[0])[2]
            difs[(lab, mh)] = (d, d2)
            P(f"  [{lab:10s} {mh:5s}] T1 {fmt(gs[0])} | T2 {fmt(gs[1])} | T3 {fmt(gs[2])} | dif W {d:+4.0f} W2 {d2:+4.0f}")
        if lab == "todos" and ("todos", "m1") in difs and ("todos", "m2") in difs:
            a, b = difs[("todos", "m1")], difs[("todos", "m2")]
            ok = (a[0] > 0) == (b[0] > 0) and (a[1] > 0) == (b[1] > 0) and a[0] * a[1] > 0
            P(f"  -> {'PISTA (misma dirección W y W2 en ambas mitades)' if ok else 'no se sostiene en ambas mitades'}")
            if ok: RANK.append((min(abs(a[0]), abs(b[0])), k, c, 2 if a[0] > 0 else 0))
RANK.sort(reverse=True)
P("   (si los dos cortes coinciden, T1 = <= corte y T3 = > corte; sin T2)")
P("\n2) RANKING de pistas por la menor |dif W| entre mitades: " + "; ".join(f"{k} T{g+1} ({m:.0f} pp)" for m, k, c, g in RANK))
# --- captura trail30
def trail(e, modo):
    mx = e["p0"]; t0 = e["t0"]
    for c in e["v"]:
        if c[0] <= t0: continue
        o, h, l, cl = c[1:5]; nv = mx * 0.7
        if l <= nv: return (min(o, nv) if modo == "a" else min(o, cl, nv)) / e["p0"]
        mx = max(mx, h)
    return e["v"][-1][4] / e["p0"]
def cap(lab, L):
    if not L: return
    for modo, nm in (("a", "relleno a min(open,nivel)"), ("b", "relleno b min(open,close,nivel)")):
        u = [(e, 20 * trail(e, modo) * 0.94 - 20) for e in L]
        top = {e["tok"] for e, x in sorted(u, key=lambda z: -z[1])[:3]}
        P(f"  {lab:38s} {nm:32s} n {len(L):4d} | total {sum(x for e, x in u):+8.1f} | sin top3 {sum(x for e, x in u if e['tok'] not in top):+8.1f} | m1 {sum(x for e, x in u if e['ts'] < corte):+8.1f} | m2 {sum(x for e, x in u if e['ts'] >= corte):+8.1f}")
P("\n3) CAPTURA trail30, 20 USD, 6 % costos, sin tope")
cap("BASE sin filtro", T)
for m, k, c, g in RANK[:3]:
    cap(f"{k} T{g+1}", [e for e in T if grupo(e, k, c) == g])
    for lab, fn in SUBS[1:]:
        L = [e for e in T if fn(e) and grupo(e, k, c) == g]
        if len(L) >= 15: cap(f"  {k} T{g+1} [{lab}]{' débil' if len(L) < 30 else ''}", L)
import itertools
for (_, k1, c1, g1), (_, k2, c2, g2) in itertools.combinations(RANK[:3], 2):
    cap(f"{k1} T{g1+1} y {k2} T{g2+1}", [e for e in T if grupo(e, k1, c1) == g1 and grupo(e, k2, c2) == g2])
    for lab, fn in SUBS[1:3]:
        cap(f"  {k1} T{g1+1} y {k2} T{g2+1} [{lab}]", [e for e in T if fn(e) and grupo(e, k1, c1) == g1 and grupo(e, k2, c2) == g2])
    L = [e for e in T if grupo(e, k1, c1) == g1 and grupo(e, k2, c2) == g2]
    P(f"     % W / W2 combinado: {fmt(L)} | m1 {fmt([e for e in L if e['ts'] < corte])} | m2 {fmt([e for e in L if e['ts'] >= corte])}")
open("datos/estudios/integral/features_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
