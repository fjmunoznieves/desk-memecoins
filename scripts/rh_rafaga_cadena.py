"""Ráfaga RH sin granja: control de realidad EN CADENA (27-dic). 178 de 259 señales cerraban con 'último precio' porque el grabador dejó
de anotar el token antes de 24 h. Aquí, para cada señal: pool del grabador (v4 PoolManager), Swap logs desde la entrada (+60 s) hasta +24 h,
precio = ETH por token desde sqrtPriceX96. Salida TP x2 / piso -50 % / 24 h; costo 2 %. Si el pool no tiene swaps después de la entrada
o su último swap es < 23 h y el precio final < 10 % de la entrada = -20 (muerto). Pools no v4: aparte.
Salida datos/estudios/fran23/rh_rafaga_cadena*"""
import json, gzip, glob, os, time, urllib.request, collections, datetime as dt, concurrent.futures as cf
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"; RAMA = os.environ.get("RAMA", "/tmp/rama_evm")
def rpc(m, p):
    for i in range(5):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(2 + 3 * i)
S = json.load(open("datos/estudios/fran23/rh_rafaga_evm.json"))
TOKS = {x["tok"] for x in S}; POOL = collections.defaultdict(collections.Counter); BLK = []
for f in glob.glob(f"{RAMA}/evm_min/*/*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        if '"robinhood"' not in l: continue
        try: d = json.loads(l)
        except Exception: continue
        t = str(d.get("token", "")).lower()
        if d.get("bloque") and d.get("t"): BLK.append((dt.datetime.fromisoformat(d["t"].replace("Z", "+00:00")).timestamp(), int(d["bloque"])))
        if t in TOKS and d.get("pool"): POOL[t][d["pool"].lower()] += 1
BLK.sort(); import bisect; KT = [x[0] for x in BLK]
def bloque(ts):
    i = min(max(bisect.bisect_left(KT, ts), 1), len(BLK) - 1); (t0, b0), (t1, b1) = BLK[i - 1], BLK[i]
    return int(b0 + (ts - t0) * (b1 - b0) / max(t1 - t0, 1e-9))
lat = int(rpc("eth_blockNumber", []), 16)
def logs(a, z, topics):
    L = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(a), "toBlock": hex(min(z, lat)), "topics": topics}])
    if L is not None: return L
    if z - a < 500: return []
    m = (a + z) // 2; return logs(a, m, topics) + logs(m + 1, z, topics)
def uno(x):
    tok = x["tok"]; pc = POOL.get(tok)
    if not pc: return dict(x, cadena=None, cmotivo="sin pool")
    pool = pc.most_common(1)[0][0]
    if len(pool) != 66: return dict(x, cadena=None, cmotivo="no v4")
    te = x["t"] + 60; b0 = bloque(te - 120); b1 = bloque(te + 86400 + 600)
    L = []; a = b0
    while a <= b1: L += logs(a, min(a + 100000, b1), [SWAP, pool]); a += 100001
    pr = []
    for g in L:
        d = g["data"][2:]; sq = int(d[128:192], 16)
        if sq: pr.append((int(g["blockNumber"], 16), (2 ** 192) / (sq * sq)))   # ETH por token (currency0 = ETH)
    pr.sort(); be = bloque(te); pr2 = [p for p in pr if p[0] >= be]
    if not pr2: return dict(x, cadena=-20.0, cmotivo="sin swaps tras entrada (-20)", nsw=len(pr))
    p0 = pr2[0][1]; bfin = bloque(te + 86400)
    for b, p in pr2[1:]:
        if b > bfin: return dict(x, cadena=20 * p / p0 * 0.98 - 20, cmotivo="24h", nsw=len(pr2))
        if p >= 2 * p0: return dict(x, cadena=19.2, cmotivo="tp", nsw=len(pr2))
        if p <= 0.5 * p0: return dict(x, cadena=-10.2, cmotivo="piso", nsw=len(pr2))
    pf = pr2[-1][1]
    if pr2[-1][0] < bloque(te + 23 * 3600) and pf < 0.1 * p0: return dict(x, cadena=-20.0, cmotivo="muerto (-20)", nsw=len(pr2))
    return dict(x, cadena=20 * pf / p0 * 0.98 - 20, cmotivo="último swap", nsw=len(pr2))
with cf.ThreadPoolExecutor(8) as ex: R = list(ex.map(uno, S))
L = []
def p(s): L.append(s); print(s)
def rep(nom, X, k):
    u = [x[k] for x in X if x.get(k) is not None]; D = collections.defaultdict(float)
    for x in X:
        if x.get(k) is not None: D[dt.datetime.utcfromtimestamp(x["t"]).strftime("%m-%d")] += x[k]
    p(f"{nom}: n {len(u)} | ganan {sum(1 for v in u if v>0)} | ganancias {sum(v for v in u if v>0):+.1f} / pérdidas {sum(v for v in u if v<=0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]):+.1f} | días + {sum(1 for v in D.values() if v>0)}/{len(D)}")
corte = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc).timestamp()
p("Ráfaga RH sin granja — precio EN CADENA (Swap v4) | 20 USD, costo 2 %, muerto = -20")
p("motivos cadena: " + str(dict(collections.Counter(x["cmotivo"] for x in R))))
for nom, X in (("8-21 dic", [x for x in R if x["t"] < corte]), ("22-27 dic (no vistos)", [x for x in R if x["t"] >= corte])):
    rep(nom + " CADENA", X, "cadena"); rep(nom + " grabador (mismas)", [x for x in X if x.get("cadena") is not None], "usd")
json.dump(R, open("datos/estudios/fran23/rh_rafaga_cadena.json", "w")); open("datos/estudios/fran23/rh_rafaga_cadena_resumen.txt", "w").write("\n".join(L) + "\n")
