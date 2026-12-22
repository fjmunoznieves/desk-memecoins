"""Billeteras Solana (22-dic, Fran: seguir a las 100 mejores billeteras con lista renovada). Usa el grabador (solana_min, todas las
operaciones pump.fun y PumpSwap con billetera). Cada día: ranking por ganancia realizada en los VENT días anteriores (solo ventas reales),
top 100 (≥3 tokens, ≤3000 operaciones), y anota la 1.ª compra del día de cada token por una top. Para cada entrada guarda el camino de
precio (último precio por minuto, 24 h) de las operaciones de TODOS. Salida datos/estudios/sol_bill/entradas_v<VENT>.json.gz."""
import gzip, json, glob, os, sys, collections, datetime as dt
VENT = int(os.environ.get("VENT", 3)); TOP = 100; BASE = os.environ.get("BASE", "solana_min")
D = "datos/estudios/sol_bill"; os.makedirs(D, exist_ok=True)
dias = sorted(d for d in os.listdir(BASE) if d[:2] == "20")
def leer(d):
    for f in sorted(glob.glob(f"{BASE}/{d}/*.jsonl.gz")):
        try:
            for l in gzip.open(f, "rt"):
                if '"trader"' not in l: continue
                try: e = json.loads(l)
                except ValueError: continue
                tp = e.get("txType", "")
                if tp not in ("buy", "sell", "ps_buy", "ps_sell"): continue
                m = e.get("mint", ""); p = e.get("precio") or 0; s = e.get("sol") or 0
                if not m.endswith("pump") or p <= 0 or s <= 0: continue
                yield (e.get("sig"), m, e.get("ts") or int(e["t"]), e["trader"], tp.endswith("buy"), s, p)
        except (EOFError, OSError) as ex: print("archivo roto", f, ex, flush=True)
def agregar(d):
    A = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]); O = collections.Counter(); P = collections.defaultdict(dict); vistos = set(); compras = []
    X = list(leer(d)); malos = {x[1] for x in X if x[5] > 100}   # granjas / pools con otra moneda de cotización
    for sig, m, ts, w, b, s, p in X:
        if m in malos: continue
        k = (sig, w, b)
        if k in vistos: continue
        vistos.add(k); O[w] += 1; a = A[(w, m)]
        if b: a[0] += s; a[1] += s / p; compras.append((ts, m, w, s))
        else: a[2] += s; a[3] += s / p
        P[m][ts // 60] = p
    return A, O, P, sorted(compras), malos
C = {}
def dia_(d):
    if d not in C: C[d] = agregar(d); print(d, "pares", len(C[d][0]), flush=True)
    return C[d]
ent = []
for i, d in enumerate(dias):
    if i < VENT: continue
    P = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]); N = collections.Counter()
    for dd in dias[i - VENT:i]:
        for k, a in dia_(dd)[0].items():
            q = P[k]; q[0] += a[0]; q[1] += a[1]; q[2] += a[2]; q[3] += a[3]
        N.update(dia_(dd)[1])
    R = collections.Counter(); NT = collections.Counter()
    for (w, m), (B, qb, Sv, qs) in P.items():
        if qb <= 0 or Sv <= 0: continue
        R[w] += Sv - B * min(1, qs / qb); NT[w] += 1
    cand = [w for w in R if NT[w] >= 3 and N[w] <= 3000]
    top = sorted(cand, key=lambda w: -R[w])[:TOP]; ts_ = set(top)
    json.dump({"dia": d, "top": [[w, round(R[w], 2), NT[w], N[w]] for w in top]}, open(f"{D}/top_{d}_v{VENT}.json", "w"))
    visto = set(k[1] for k in P)  # tokens ya operados por alguien en la ventana no excluyen; solo 1.ª por token del día
    usados = set()
    sig_d = dias[i + 1] if i + 1 < len(dias) else None
    for ts, m, w, s in dia_(d)[3]:
        if w not in ts_ or m in usados: continue
        usados.add(m)
        cam = {}
        for dd in (d, sig_d):
            if dd:
                for mi, p in dia_(dd)[2].get(m, {}).items():
                    if ts // 60 <= mi <= ts // 60 + 1440: cam[mi] = p
        ent.append({"dia": d, "ts": ts, "mint": m, "bill": w, "sol": s, "r_bill": round(R[w], 2), "camino": sorted(cam.items())})
    print(d, "tokens excluidos (op >100 SOL)", len(dia_(d)[4]), flush=True)
    print(d, "top", len(top), "entradas", len(usados), flush=True)
    for x in list(C):
        if x <= dias[i - VENT]: C.pop(x, None)
json.dump(ent, gzip.open(f"{D}/entradas_v{VENT}.json.gz", "wt")); print("total entradas", len(ent))
