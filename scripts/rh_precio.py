"""Precio on-chain Robinhood (22-dic): para las entradas del estudio de billeteras, serie de precio del token en su pool principal
24 h desde la entrada, leída de la cadena (v4: Swap del PoolManager con sqrtPriceX96; v2: Sync del par). Resuelve los huecos de velas GT.
Entrada datos/estudios/rh_bill/precio_in.json. Salida datos/estudios/rh_bill/precio_out.jsonl.gz [bloque, precio en moneda contraria]."""
import json, gzip, os, time, urllib.request
D = "datos/estudios/rh_bill"; U = "https://rpc.mainnet.chain.robinhood.com"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 16000))
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"; SWAP4 = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"], None
            return None, str(r.get("error"))[:200]
        except Exception as e: err = str(e)[:100]; time.sleep(2 + 3 * i)
    return None, err
def logs(f, a, b):
    out = []; pila = [(a, b)]
    while pila:
        x, y = pila.pop(); f2 = dict(f, fromBlock=hex(x), toBlock=hex(y)); r, e = rpc("eth_getLogs", [f2])
        if r is None:
            if y - x > 200: m = (x + y) // 2; pila += [(x, m), (m + 1, y)]; continue
            return None
        out += r
    return out
C0 = {}
for l in gzip.open("datos/estudios/rh180/pares.jsonl.gz", "rt"):
    o = json.loads(l); C0[o["par"].lower()] = (o["c0"].lower(), o["c1"].lower())
E = json.load(open(f"{D}/precio_in.json")); OUT = f"{D}/precio_out.jsonl.gz"
hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError): pass
f = gzip.open(OUT, "at"); n = 0
for e in E:
    if time.time() > FIN: break
    t = e["tok"].lower(); pool = e["pool"].lower()
    if t in hecho: continue
    serie = []; c0 = None
    if len(pool) == 66:
        L = logs({"address": PM, "topics": [SWAP4, pool]}, e["b0"], e["b1"])
        cc = C0.get(pool); c0 = cc[0] if cc else None
        for x in L or []:
            d = x["data"][2:]; sp = int(d[128:192], 16)
            if sp == 0: continue
            p = (sp / 2 ** 96) ** 2   # moneda1 por moneda0
            serie.append([int(x["blockNumber"], 16), p])
        inv = (c0 != t) if c0 else None   # si el token es moneda1, su precio es 1/p
    else:
        L = logs({"address": pool, "topics": [SYNC]}, e["b0"], e["b1"])
        tk0, _ = rpc("eth_call", [{"to": pool, "data": "0x0dfe1681"}, "latest"]); c0 = ("0x" + tk0[-40:]).lower() if tk0 else None
        for x in L or []:
            d = x["data"][2:]; r0 = int(d[:64], 16); r1 = int(d[64:128], 16)
            if r0 and r1: serie.append([int(x["blockNumber"], 16), r1 / r0])
        inv = (c0 != t) if c0 else None
    if inv: serie = [[b, 1 / p] for b, p in serie if p]
    f.write(json.dumps({"tok": t, "pool": pool, "e0": e["e0"], "orient": inv is not None, "ok": L is not None, "serie": serie}) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n, "de", len(E))
