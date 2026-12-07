"""Fran 7-dic 15:31 UTC: Meteora, Raydium, otras plataformas, ETCH, BAGS. Por plataforma (dex del pool principal en GT y sufijo del contrato):
cuántos tokens, cuántos llegan a 200k / 500k / 1M después de entrar, y resultado TP x2/-50 (velas 1 h, 20 USD, 6 % costos), entrada en la 1.ª foto
del escaneo en 50-100k y en 100-200k (liq >= 15k). También 'liq > MC' por plataforma. Universo: memes Solana de la tabla grupos MC (18-nov->4-dic).
Salida: datos/estudios/integral/plataformas_solana.txt"""
import gzip, json, glob, re, collections
src = open("scripts/capas_por_tramo.py").read()
exec(src[:src.index('p("CAPAS POR TRAMO')])
DEX = {}
for fn in sorted(glob.glob("datos/estudios/solana_hist/hora/velas_*.jsonl.gz")):
    for l in gzip.open(fn, "rt"):
        try: d = json.loads(l)
        except ValueError: continue
        P = [p for p in d["pools"] if p.get("vh")]
        if P and d["tok"] not in DEX: DEX[d["tok"]] = max(P, key=lambda p: sum(c[5] for c in p["vh"])).get("dex", "?")
def suf(t):
    for s in ("pump", "bonk", "BAGS", "ETCH", "moon", "meta"):
        if t.endswith(s): return s
    return "sin sufijo"
def fam(dx):
    for k, v in (("pump", "PumpSwap/pump.fun"), ("meteora", "Meteora"), ("raydium", "Raydium"), ("orca", "Orca")):
        if k in dx: return v
    return dx
def medir2(t, ts):
    desp = [c for c in t["v"] if c[0] > ts]
    if len(desp) < 2 or not desp[0][1]: return None
    e = desp[0][1]; res = None
    for j, c in enumerate(desp):
        if c[4] >= 2 * e: res = .94; break
        if c[4] <= .5 * e: res = (min(c[4], desp[j + 1][1]) if j + 1 < len(desp) else c[4]) / e - 1.06; break
    cl = [min(desp[j][4], desp[j + 1][4]) if j + 1 < len(desp) else desp[j][4] for j in range(len(desp))]
    return 20 * (res if res is not None else desp[-1][4] / e - 1.06), max(cl) * t["sup"]
def tabla(et, S, clave):
    G = collections.defaultdict(list)
    for x in S: G[clave(x)].append(x)
    p(f"\n{et}")
    p(f"  {'grupo':<22} n    | llega 200k | 500k | 1M  | ganan | ganancias | pérdidas | NETO     | sin top3")
    for k, L in sorted(G.items(), key=lambda kv: -len(kv[1])):
        if len(L) < 3: continue
        u = [x["usd"] for x in L]; n = len(L)
        p(f"  {k:<22} {n:>4} | {100*sum(x['mx']>=2e5 for x in L)/n:5.0f} %    | {100*sum(x['mx']>=5e5 for x in L)/n:3.0f} % | {100*sum(x['mx']>=1e6 for x in L)/n:3.0f} % | {100*sum(v>0 for v in u)/n:4.0f} % | {sum(v for v in u if v>0):+8.1f}  | {sum(v for v in u if v<=0):+8.1f} | {sum(u):+8.1f} | {sum(sorted(u)[:-3]) if n>3 else 0:+8.1f}")
p("PLATAFORMAS SOLANA (memes 18-nov->4-dic, velas 1 h; TP x2/-50, 20 USD, 6 % costos; 'llega' = MC máx sostenido DESPUÉS de entrar)")
TODOS = collections.Counter(fam(DEX.get(t["tok"], "?")) for t in V); p("tokens en la tabla por plataforma: " + ", ".join(f"{k} {v}" for k, v in TODOS.most_common(8)))
TODOS = collections.Counter(suf(t["tok"]) for t in V); p("por sufijo: " + ", ".join(f"{k} {v}" for k, v in TODOS.most_common(8)))
for lo, hi, et in TR[:2]:
    vis = set(); S = []
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in vis or not (lo <= mc < hi) or lq < 15000 or t not in Vd: continue
        vis.add(t); m = medir2(Vd[t], ts)
        if m: S.append(dict(tok=t, usd=m[0], mx=m[1], dex=fam(DEX.get(t, "?")), suf=suf(t), liqmc=lq / mc > 1))
    tabla(f"TRAMO {et} por PLATAFORMA (dex del pool principal)", S, lambda x: x["dex"])
    tabla(f"TRAMO {et} por SUFIJO del contrato", S, lambda x: x["suf"])
    tabla(f"TRAMO {et}: liq > MC por plataforma", [x for x in S if x["liqmc"]], lambda x: x["dex"] + " / " + x["suf"])
open("datos/estudios/integral/plataformas_solana.txt", "w").write("\n".join(out) + "\n")
