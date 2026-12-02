# Estudio X (Fran 2-dic 21:38 UTC aprobó): ¿entrar tras un post de X deja plata con salidas reales?
# Paper, solo lectura. Velas 1 min (datos/estudios/x/velas), posts (apify/twapi/getx), grupos G (>=500k) y C (<500k, azar seed 11).
# Entrada: cierre de la vela del minuto siguiente al post (latencia 1-2 min; si no hay vela en 5 min, no entra).
# 20 USD por entrada, 6 % de costos ida y vuelta. Una entrada por token y regla.
# Salidas: S1 stop -20 % + trailing 30 % desde el máximo (referencia del desk); S2 reglas sombra del desk
# (stop -20 %, TP1 50 % a +60 %, TP2 25 % a +120 %, resto trailing 20 %, time stop 45 min sin TP1). Cierre forzado a 36 h del pool.
# Peso real: la muestra tiene ~1 control por cada 3-4 grandes; en la población hay muchos más chicos -> media ponderada.
import gzip, json, glob, csv, math, statistics as st, collections as co, datetime as dt, sys, os
D = "datos/estudios/x"; PF = "/mnt/project-files/desk/estudios/x_2dic"
P = lambda s: dt.datetime.strptime(s, '%a %b %d %H:%M:%S %z %Y').timestamp()
norm = lambda t: t if t.endswith("pump") else t + "pump"
G = {norm(x["token"]) for x in json.load(open(f"{PF}/cola.json"))}
C = {norm(x["token"]) for x in json.load(open(f"{PF}/control.json"))}
ath = {}
for f in glob.glob("datos/estudios/creadores/ath_*.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"):
        ath[r["token"]] = r
pools = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t")}
V = {}
for f in glob.glob(f"{D}/velas/*.gz"):
    for l in gzip.open(f, "rt"):
        x = json.loads(l)
        if len(x["v"]) >= 5: V[x["token"]] = x
TW = {}
for f in sorted(glob.glob(f"{D}/apify*.jsonl") + glob.glob(f"{D}/twapi*.jsonl") + glob.glob(f"{D}/getx*.jsonl")):
    for l in open(f):
        x = json.loads(l)
        if x["n"] > len(TW.get(x["token"], [])): TW[x["token"]] = x["tweets"]

# pesos: población pump con pool en la misma ventana de fechas que la muestra con velas
t0s = [V[t]["t0"] for t in V]
lo, hi = min(t0s), max(t0s)
def en_ventana(t):
    p = pools.get(t)
    return p and p.get("creado") and t.endswith("pump") and lo <= float(p["creado"]) / 1000 <= hi
pob = co.Counter()
for t, r in ath.items():
    if en_ventana(t) and r.get("mc_max"):
        try: pob["G" if float(r["mc_max"]) >= 5e5 else "C"] += 1
        except ValueError: pass
mues = co.Counter("G" if t in G else "C" for t in (G | C) if en_ventana(t))
W = {g: pob[g] / mues[g] if mues[g] else 0 for g in "GC"}

def regla(tw, nombre):
    ps = sorted((P(w["t"]), w.get("seg") or 0, w.get("h")) for w in tw if w.get("t"))
    if nombre == "1er post": return ps[0][0] if ps else None
    if nombre == "1a cuenta >=10k": return next((s for s, f, h in ps if f >= 1e4), None)
    if nombre == "1a cuenta >=100k": return next((s for s, f, h in ps if f >= 1e5), None)
    if nombre in ("3a cuenta", "5a cuenta"):
        k = 3 if nombre == "3a cuenta" else 5; vis = []
        for s, f, h in ps:
            if h not in vis: vis.append(h)
            if len(vis) == k: return s
    return None

def salir(v, i0, p0, modo):
    if modo == "S1":
        pico = p0
        for ts, o, h, l, c, vol in v[i0 + 1:]:
            stop = max(p0 * 0.8, pico * 0.7)
            if l <= stop: return stop / p0 - 1, ts
            pico = max(pico, h)
        return v[-1][4] / p0 - 1, v[-1][0]
    pos, pnl, tp1, tp2, peak, stop = 1.0, 0.0, False, False, p0, p0 * 0.8
    for k, (ts, o, h, l, c, vol) in enumerate(v[i0 + 1:]):
        if l <= stop: return pnl + pos * (stop / p0 - 1), ts
        if not tp1 and h >= p0 * 1.6: pnl += 0.5 * 0.6; pos -= 0.5; tp1 = True; stop = p0
        if tp1 and not tp2 and h >= p0 * 2.2: pnl += 0.25 * 1.2; pos -= 0.25; tp2 = True
        peak = max(peak, h)
        if tp1: stop = max(stop, peak * 0.8)
        if not tp1 and k + 1 >= 45: return pnl + pos * (c / p0 - 1), ts
    return pnl + pos * (v[-1][4] / p0 - 1), v[-1][0]

REGLAS = ["1er post", "1a cuenta >=10k", "1a cuenta >=100k", "3a cuenta", "5a cuenta"]
OPS = []
for t, x in V.items():
    if t not in G and t not in C or t not in TW: continue
    v = x["v"]; ts = [c[0] for c in v]; sup = float((ath.get(t) or {}).get("supply") or 0)
    for rg in REGLAS:
        s = regla(TW[t], rg)
        if s is None or s < ts[0] - 60 or s > ts[-1]: continue
        i0 = next((i for i, a in enumerate(ts) if a >= s + 60), None)
        if i0 is None or ts[i0] - s > 360: continue
        p0 = v[i0][4]
        if not p0: continue
        for modo in ("S1", "S2"):
            r, tsal = salir(v, i0, p0, modo)
            OPS.append(dict(token=t, g="G" if t in G else "C", regla=rg, modo=modo, ent=ts[i0], sal=tsal, ret=r,
                            usd=20 * r - 20 * 0.06, min_pool=(ts[i0] - x["t0"]) / 60, mc=p0 * sup,
                            cuentas=len({w.get("h") for w in TW[t] if w.get("t") and P(w["t"]) <= s})))

def tab(S, et):
    if not S: return
    u = sorted(o["usd"] for o in S); n = len(u)
    sin3 = sum(u[:-3]) if n > 3 else 0
    med = sorted(S, key=lambda o: o["ent"]); h = n // 2
    m1, m2 = sum(o["usd"] for o in med[:h]), sum(o["usd"] for o in med[h:])
    gana = sum(1 for x in u if x > 0) * 100 // n
    print(f"  {et:34s} n {n:4d} | suma {sum(u):8.1f} | media {sum(u)/n:6.2f} | gana {gana:3d}% | sin top3 {sin3:8.1f} | mitad1 {m1:8.1f} | mitad2 {m2:8.1f}")

def ponderada(S):
    g = [o["usd"] for o in S if o["g"] == "G"]; c = [o["usd"] for o in S if o["g"] == "C"]
    if not g or not c: return None
    # media por operación en la población: cada token C vale W[C], cada G vale W[G]
    return (sum(g) * W["G"] + sum(c) * W["C"]) / (len(g) * W["G"] + len(c) * W["C"])

def tope(S):
    """Tope 100 USD, 20 por entrada, máx 5 abiertas, caja baja con pérdidas; orden cronológico."""
    caja, abiertas, tomadas, saltadas = 100.0, [], 0, 0
    for o in sorted(S, key=lambda o: o["ent"]):
        for a in [a for a in abiertas if a["sal"] <= o["ent"]]:
            caja += 20 + a["usd"]; abiertas.remove(a)
        if len(abiertas) >= 5 or caja < 20: saltadas += 1; continue
        caja -= 20; abiertas.append(o); tomadas += 1
    for a in abiertas: caja += 20 + a["usd"]
    return round(caja - 100, 1), tomadas, saltadas

print(f"Muestra con velas: {len(V)} tokens ({sum(1 for t in V if t in G)} G, {sum(1 for t in V if t in C)} C). "
      f"Ventana {dt.datetime.fromtimestamp(lo, dt.timezone.utc):%Y-%m-%d} a {dt.datetime.fromtimestamp(hi, dt.timezone.utc):%Y-%m-%d}")
print(f"Población pump con pool en la ventana: G {pob['G']}, C {pob['C']}; muestra en ventana G {mues['G']}, C {mues['C']}; peso G {W['G']:.2f}, C {W['C']:.2f}")
for modo in ("S1", "S2"):
    print(f"\n=== Salida {modo} ({'stop -20 % + trailing 30 %' if modo == 'S1' else 'reglas sombra del desk'}) ===")
    for rg in REGLAS:
        S = [o for o in OPS if o["regla"] == rg and o["modo"] == modo]
        pw = ponderada(S)
        print(f"{rg}: media ponderada por operación en la población {pw:.2f} USD" if pw is not None else rg)
        tab([o for o in S if o["g"] == "G"], "G (>=500k)")
        tab([o for o in S if o["g"] == "C"], "C (<500k)")
        tc = tope([o for o in S if o["g"] == "C"]); tg = tope(S)
        print(f"  tope 100 USD: solo C {tc[0]} USD ({tc[1]} tomadas, {tc[2]} saltadas) | G+C muestra {tg[0]} USD ({tg[1]}/{tg[2]})")
# variables, con S1 y regla 1a cuenta >=10k
print("\n=== Variables (S1, 1a cuenta >=10k), G y C por separado ===")
S = [o for o in OPS if o["regla"] == "1a cuenta >=10k" and o["modo"] == "S1"]
for nombre, f, cortes in (("minutos desde el pool", "min_pool", [(0, 30), (30, 120), (120, 360), (360, 1e9)]),
                          ("MC a la entrada", "mc", [(0, 1e5), (1e5, 3e5), (3e5, 1e6), (1e6, 1e12)]),
                          ("cuentas distintas antes", "cuentas", [(0, 2), (2, 5), (5, 10), (10, 1e9)])):
    print(nombre)
    for a, b in cortes:
        for g in "GC":
            tab([o for o in S if o["g"] == g and a <= o[f] < b], f"{g} {a:g}-{b:g}")
json.dump(OPS, open("/tmp/x_sim_ops.json", "w"))
