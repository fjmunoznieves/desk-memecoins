# Baja todos los logs de un par (Swap/Sync/Mint/Burn) por rango de bloques, endpoint público sin cuenta.
import json, os, sys, time, gzip, urllib.request
URL = "https://bsc-mainnet.nodereal.io/v1/64a9df0874fb4a93b9d0a3849de012d3"
par = os.environ["PAR"].lower(); a = int(os.environ["DESDE"]); out = os.environ["SALIDA"]
def rpc(m, p):
    for i in range(6):
        try:
            r = urllib.request.Request(URL, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            j = json.load(urllib.request.urlopen(r, timeout=60))
            if "error" in j: raise Exception(j["error"])
            return j["result"]
        except Exception as e:
            print("reintento", m, e); time.sleep(3 + i * 3)
    raise SystemExit("falla rpc")
b = int(rpc("eth_blockNumber", []), 16)
logs = []
x = a
while x <= b:
    y = min(x + 9999, b)
    L = rpc("eth_getLogs", [{"address": par, "fromBlock": hex(x), "toBlock": hex(y)}])
    logs += L; print(x, y, len(L), flush=True); x = y + 1
ts = {}
bl = sorted({int(l["blockNumber"], 16) for l in logs})
muestra = sorted(set(bl[::200] + bl[:400] + [bl[-1]] if bl else []))
for k in muestra:
    ts[k] = int(rpc("eth_getBlockByNumber", [hex(k), False])["timestamp"], 16)
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump({"par": par, "desde": a, "hasta": b, "logs": logs, "ts": ts}, gzip.open(out, "wt"))
print("logs", len(logs), "bloques ts", len(ts))
