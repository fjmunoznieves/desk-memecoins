"""Precio on-chain Robinhood v2 (22-dic): para cada entrada (top / azar / peores billeteras) busca TODOS los pools del token en la lista
de pares (v2 y v4), lee sus swaps en la ventana de 24 h y se queda con el pool con más swaps. Solo lectura.
Entrada datos/estudios/rh_bill/precio2_in.json. Salida datos/estudios/rh_bill/precio2_out.jsonl.gz."""
import json, gzip, os, time, urllib.request, collections
D = "datos/estudios/rh_bill"; U = "https://rpc.mainnet.chain.robinhood.com"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"; SWAP4 = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
def rpc(m, p):
    err = None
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
        x, y = pila.pop(); r, e = rpc("eth_getLogs", [dict(f, fromBlock=hex(x), toBlock=hex(y))])
        if r is None:
            if y - x > 200: m = (x + y) // 2; pila += [(x, m), (m + 1, y)]; continue
            return None
        out += r
    return out
POOLS = collections.defaultdict(list)
for l in gzip.open("datos/estudios/rh180/pares.jsonl.gz", "rt"):
    o = json.loads(l); c0 = o["c0"].lower(); c1 = o["c1"].lower(); p = o["par"].lower()
    POOLS[c0].append((p, o["tipo"], c0)); POOLS[c1].append((p, o["tipo"], c0))
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); ENT = os.environ.get("ENT", "precio2")
E = json.load(open(f"{D}/{ENT}_in.json"))[SH::NS]; OUT = f"{D}/{ENT}_out_{SH:02d}.jsonl.gz" if NS > 1 else f"{D}/{ENT}_out.jsonl.gz"; hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): o = json.loads(l); hecho.add((o["sel"], o["tok"], o["e0"]))
    except (EOFError, OSError): pass
f = gzip.open(OUT, "at"); n = 0
for e in E:
    if time.time() > FIN: break
    t = e["tok"].lower()
    if (e["sel"], t, e["e0"]) in hecho: continue
    mejor = None
    for p, tipo, c0 in POOLS.get(t, [])[:6]:
        serie = []
        if tipo == "v4":
            L = logs({"address": PM, "topics": [SWAP4, p]}, e["b0"], e["b1"])
            for x in L or []:
                sp = int(x["data"][2:][128:192], 16)
                if sp: serie.append([int(x["blockNumber"], 16), (sp / 2 ** 96) ** 2])
        else:
            L = logs({"address": p, "topics": [SYNC]}, e["b0"], e["b1"])
            for x in L or []:
                d = x["data"][2:]; r0 = int(d[:64], 16); r1 = int(d[64:128], 16)
                if r0 and r1: serie.append([int(x["blockNumber"], 16), r1 / r0])
        if c0 != t: serie = [[b, 1 / q] for b, q in serie if q]
        if mejor is None or len(serie) > len(mejor[1]): mejor = (p, serie)
    f.write(json.dumps({"sel": e["sel"], "tok": t, "e0": e["e0"], "pool": mejor[0] if mejor else None, "npools": len(POOLS.get(t, [])), "serie": mejor[1] if mejor else []}) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n, "de", len(E))
