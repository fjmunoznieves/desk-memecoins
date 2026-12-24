"""RH 180 d COMPLETO por tramos de 30 días (24-dic, pedido Fran: datos reales, no muestra). Solo lectura.
Recorre TODOS los swaps v4 (PoolManager) y todos los Sync v2 de la cadena en un tramo de bloques
y guarda por pool: n swaps, primer/último bloque, los 2 precios q más altos y más bajos (q = precio de c0 en c1).
Salida datos/estudios/rh_todo30/sh_XX.json.gz + estado sh_XX.est (reanuda)."""
import json, gzip, os, time, urllib.request
U = "https://rpc.mainnet.chain.robinhood.com"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP4 = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
B0, B1 = 231348, 143373257
# 24-dic 10:45 (idea Fran): tramos de 30 días, tramo 0 = los 30 días más recientes (cortes por bloque desde fechas exactas de rh180).
CORTES = [B1 + 1, 119922664, 95161992, 69706759, 44056540, 18200961, B0]
SH = int(os.environ.get("SHARD", 0))
a_sh = CORTES[SH + 1]; b_sh = CORTES[SH] - 1
D = "datos/estudios/rh_todo30"; os.makedirs(D, exist_ok=True)
OUT = f"{D}/sh_{SH:02d}.json.gz"; EST = f"{D}/sh_{SH:02d}.est"
def rpc(m, p):
    for i in range(5):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            return r.get("result")
        except Exception: time.sleep(2 + 3 * i)
    return None
P = json.load(gzip.open(OUT, "rt")) if os.path.exists(OUT) else {}
b = int(open(EST).read()) if os.path.exists(EST) else a_sh
paso = 20000
def add(k, blk, q):
    r = P.get(k)
    if r is None: P[k] = [1, blk, blk, q, 0.0, q, 0.0]; return
    r[0] += 1; r[2] = blk
    if q > r[3]: r[4] = r[3]; r[3] = q
    elif q > r[4]: r[4] = q
    if q < r[5]: r[6] = r[5]; r[5] = q
    elif r[6] == 0 or q < r[6]: r[6] = q
def guardar():
    json.dump(P, gzip.open(OUT + ".tmp", "wt")); os.replace(OUT + ".tmp", OUT); open(EST, "w").write(str(b))
nlog = 0; t0 = time.time()
while b <= b_sh and time.time() < FIN:
    y = min(b + paso - 1, b_sh)
    r4 = rpc("eth_getLogs", [{"address": PM, "topics": [SWAP4], "fromBlock": hex(b), "toBlock": hex(y)}])
    r2 = rpc("eth_getLogs", [{"topics": [SYNC], "fromBlock": hex(b), "toBlock": hex(y)}]) if r4 is not None else None
    if r4 is None or r2 is None:
        if paso > 50: paso = max(50, paso // 2); continue
        time.sleep(10); continue
    for x in r4:
        d = x["data"][2:]; sp = int(d[128:192], 16)
        if sp: add(x["topics"][1].lower(), int(x["blockNumber"], 16), (sp / 2 ** 96) ** 2)
    for x in r2:
        d = x["data"][2:]; r0 = int(d[0:64], 16); r1 = int(d[64:128], 16)
        if r0 and r1: add(x["address"].lower(), int(x["blockNumber"], 16), r1 / r0)
    nlog += len(r4) + len(r2); b = y + 1
    if len(r4) + len(r2) < 3000: paso = min(paso * 2, 400000)
    elif len(r4) + len(r2) > 8000: paso = max(50, paso // 2)
    if nlog and nlog % 50000 < len(r4) + len(r2): guardar()
guardar()
print(f"shard {SH} bloque {b} de {a_sh}-{b_sh} ({100*(b-a_sh)/(b_sh-a_sh+1):.1f} %) pools {len(P)} logs {nlog} en {time.time()-t0:.0f}s", flush=True)
if b > b_sh: open(f"{D}/sh_{SH:02d}.fin", "w").write("1")
