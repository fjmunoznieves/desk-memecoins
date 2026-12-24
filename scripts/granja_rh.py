"""Quién está detrás de los tokens RH 'reloj' (señal min x9). Solo lectura: getLogs/getTransaction."""
import csv, json, time, urllib.request, collections, calendar
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def rpc(m, p):
    for i in range(5):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            return json.load(urllib.request.urlopen(q, timeout=30)).get("result")
        except Exception: time.sleep(1 + 2 * i)
lat = int(rpc("eth_blockNumber", []), 16)
def bts(b): return int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
tl = bts(lat)
def bloque(ts):
    lo, hi = lat - 2_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi
F = list(csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t"))
reloj = [f for f in F if f["t_senal_utc"][15] == "9"][-15:]; otros = [f for f in F if f["t_senal_utc"][15] != "9"][-15:]
out = []
for grupo, L in (("reloj", reloj), ("otro", otros)):
    for f in L:
        ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
        b = bloque(ts - 180); b2 = bloque(ts + 300)
        ini = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b - 2000), "toBlock": hex(b2), "topics": [INIT, f["pool"]]}]) or []
        sw = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b - 2000), "toBlock": hex(b2), "topics": [SWAP, f["pool"]]}]) or []
        dep = None
        if ini:
            tx = rpc("eth_getTransactionByHash", [ini[0]["transactionHash"]]); dep = tx and tx["from"]
        quien = collections.Counter(); eth = []
        for x in sw[:80]:
            tx = rpc("eth_getTransactionByHash", [x["transactionHash"]])
            if tx: quien[tx["from"]] += 1
            d = x["data"][2:]; a0 = int(d[0:64], 16); a0 = a0 - (1 << 256) if a0 >> 255 else a0
            eth.append(a0 / 1e18)
        out.append(dict(grupo=grupo, contrato=f["contrato"], motivo=f["motivo"], creador=dep, swaps=len(sw), billeteras=len(quien),
                        top=quien.most_common(3), eth_abs_med=sorted(abs(e) for e in eth)[len(eth)//2] if eth else None))
        print(json.dumps(out[-1]), flush=True)
json.dump(out, open("datos/estudios/fran23/granja_rh.json", "w"))
c = collections.Counter(o["creador"] for o in out); print("creadores", c.most_common(6))
