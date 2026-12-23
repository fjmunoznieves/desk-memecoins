"""Base Robinhood 180 d con filtros al momento de comprar (23-dic, Fran OK 11:12 UTC: "primero filtro, después regla").
Para cada token de la muestra rh180 (8.565, al azar por día) desde que nace su par: elige el pool con más swaps en 3 días
(v2 y v4, igual que rh_precio2.py) y guarda:
  serie: [bloque, precio en contraparte, lado]  lado 1 = compra del token, -1 = venta
  liq:   [bloque, delta de liquidez, quien]       v4 ModifyLiquidity (delta en L, quien = sender del evento);
         v2: Mint (+1) / Burn (-1) del par, quien = sender del evento
Solo lectura. Entrada datos/estudios/rh_bill/base_in.json; salida base_out_XX.jsonl.gz."""
import json, gzip, os, time, urllib.request, collections
D = "datos/estudios/rh_bill"; U = "https://rpc.mainnet.chain.robinhood.com"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP4 = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
MODL = "0xf208f4912782fd25c7f114ca3723a2d5dd6f3bcc3ac8db5af63baa85f711d5ec"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
MINT2 = "0x4c209b5fc8ad50758f13e2e1088ba56a560dff690a1c6fef26394f4c03821c4f"
BURN2 = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
            return None
        except Exception: time.sleep(2 + 3 * i)
    return None
def logs(f, a, b):
    out = []; pila = [(a, b)]
    while pila:
        x, y = pila.pop(); r = rpc("eth_getLogs", [dict(f, fromBlock=hex(x), toBlock=hex(y))])
        if r is None:
            if y - x > 200: m = (x + y) // 2; pila += [(x, m), (m + 1, y)]; continue
            return None
        out += r
    return out
def s(h): v = int(h, 16); return v - (1 << 255 << 1) if v >> 255 else v
POOLS = collections.defaultdict(list)
for l in gzip.open("datos/estudios/rh180/pares.jsonl.gz", "rt"):
    o = json.loads(l); c0 = o["c0"].lower(); c1 = o["c1"].lower(); p = o["par"].lower()
    POOLS[c0].append((p, o["tipo"], c0)); POOLS[c1].append((p, o["tipo"], c0))
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1))
E = json.load(open(f"{D}/base_in.json"))[SH::NS]; OUT = f"{D}/base_out_{SH:02d}.jsonl.gz"; hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError): pass
f = gzip.open(OUT, "at"); n = 0
for e in E:
    if time.time() > FIN: break
    t = e["tok"]
    if t in hecho: continue
    mejor = None
    for p, tipo, c0 in POOLS.get(t, [])[:6]:
        es0 = c0 == t; serie = []
        if tipo == "v4":
            for x in logs({"address": PM, "topics": [SWAP4, p]}, e["b0"], e["b1"]) or []:
                d = x["data"][2:]; a0 = s(d[0:64]); sp = int(d[128:192], 16)
                if not sp: continue
                q = (sp / 2 ** 96) ** 2; pr = q if es0 else (1 / q if q else 0)
                compra = (a0 < 0) if es0 else (a0 > 0)   # el pool entrega el token = compra
                serie.append([int(x["blockNumber"], 16), pr, 1 if compra else -1])
        else:
            ant = None
            for x in logs({"address": p, "topics": [SYNC]}, e["b0"], e["b1"]) or []:
                d = x["data"][2:]; r0 = int(d[:64], 16); r1 = int(d[64:128], 16)
                if not (r0 and r1): continue
                rt = r0 if es0 else r1; pr = r1 / r0 if es0 else r0 / r1
                lado = 0 if ant is None else (-1 if rt > ant else 1)   # reserva del token sube = venta
                ant = rt; serie.append([int(x["blockNumber"], 16), pr, lado])
        if mejor is None or len(serie) > len(mejor[2]): mejor = (p, tipo, serie, es0)
    r = dict(tok=t, e0=e["e0"], b0=e["b0"], npools=len(POOLS.get(t, [])))
    if mejor:
        p, tipo, serie, es0 = mejor; liq = []
        if tipo == "v4":
            for x in logs({"address": PM, "topics": [MODL, p]}, e["b0"] - 50000, e["b1"]) or []:
                liq.append([int(x["blockNumber"], 16), s(x["data"][2:][128:192]), "0x" + x["topics"][2][-40:]])
        else:
            for tp, sg in ((MINT2, 1), (BURN2, -1)):
                for x in logs({"address": p, "topics": [tp]}, e["b0"] - 50000, e["b1"]) or []:
                    liq.append([int(x["blockNumber"], 16), sg, "0x" + x["topics"][1][-40:]])
            liq.sort()
        r.update(pool=p, tipo=tipo, es0=es0, serie=serie, liq=liq)
    f.write(json.dumps(r) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n, "de", len(E))
