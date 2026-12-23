"""¿Les sacaron la liquidez a los pools que dejan de operar? (23-dic, pedido de Fran: comprobar si 'vender al último precio' era posible).
Para cada entrada de la copia RH que dejó de operar antes de 23 h sin tocar TP x2 ni piso -50:
  v2: reservas de la moneda contraparte (Sync) al entrar y en el último Sync hasta 3 h después de morir + eventos Burn.
  v4: eventos ModifyLiquidity del pool (PoolManager) desde 3 días antes de entrar hasta 3 h después de morir:
      liquidez puesta antes de entrar vs retirada entre la entrada y la muerte+3 h.
Solo lectura. Entrada datos/estudios/rh_bill/muertos_in.json, salida muertos_out.jsonl.gz."""
import json, gzip, os, time, urllib.request
D = "datos/estudios/rh_bill"; U = "https://rpc.mainnet.chain.robinhood.com"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
MODL = "0xf208f4912782fd25c7f114ca3723a2d5dd6f3bcc3ac8db5af63baa85f711d5ec"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
TRES = 3 * 3600 * 2.2; ANTES = 3 * 86400 * 2.2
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
def s256(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v
C0 = {}
for l in gzip.open("datos/estudios/rh180/pares.jsonl.gz", "rt"):
    o = json.loads(l); C0[o["par"].lower()] = o["c0"].lower()
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1))
E = json.load(open(f"{D}/muertos_in.json"))[SH::NS]; OUT = f"{D}/muertos_out_{SH:02d}.jsonl.gz"; hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): o = json.loads(l); hecho.add((o["tok"], o["e0"]))
    except (EOFError, OSError): pass
f = gzip.open(OUT, "at"); n = 0
for e in E:
    if time.time() > FIN: break
    if (e["tok"], e["e0"]) in hecho: continue
    p = e["pool"].lower(); b0 = int(e["b_ent"]); b1 = int(e["b_last"] + TRES); r = dict(tok=e["tok"], e0=e["e0"], pool=p)
    if len(p) == 66:
        L = logs({"address": PM, "topics": [MODL, p]}, int(b0 - ANTES), b1)
        if L is None: r["err"] = "logs"
        else:
            antes = sum(s256(x["data"][2:][128:192]) for x in L if int(x["blockNumber"], 16) < b0)
            mov = [(int(x["blockNumber"], 16), s256(x["data"][2:][128:192])) for x in L if int(x["blockNumber"], 16) >= b0]
            r.update(tipo="v4", liq_entrada=antes, retirado=-sum(d for _, d in mov if d < 0), agregado=sum(d for _, d in mov if d > 0),
                     b_retiro=min([b for b, d in mov if d < 0], default=None))
    else:
        q1 = C0.get(p) == e["tok"].lower()  # contraparte = reserva 1 si el token es c0
        S = logs({"address": p, "topics": [SYNC]}, b0, b1); B = logs({"address": p, "topics": [BURN]}, b0, b1)
        if S is None or B is None: r["err"] = "logs"
        else:
            rs = [int(x["data"][2:][64:128] if q1 else x["data"][2:][:64], 16) for x in S]
            r.update(tipo="v2", res_entrada=rs[0] if rs else None, res_final=rs[-1] if rs else None, burns=len(B),
                     b_retiro=min([int(x["blockNumber"], 16) for x in B], default=None))
    f.write(json.dumps(r) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n, "de", len(E))
