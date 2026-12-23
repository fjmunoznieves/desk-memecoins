"""Sonda 23-dic: qué fuente da logs históricos de un par BSC (Etherscan V2 chainid 56, Alchemy BNB). No imprime claves."""
import os, json, urllib.request
P = "0xd0f1a2a0334235a56958c9f1f3670379e06f1211"
def get(u, d=None):
    try:
        q = urllib.request.Request(u, data=json.dumps(d).encode() if d else None, headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
        return json.load(urllib.request.urlopen(q, timeout=40))
    except Exception as e: return {"exc": str(e)[:150]}
K = os.environ.get("ETHERSCAN_API_KEY", "")
r = get(f"https://api.etherscan.io/v2/api?chainid=56&module=logs&action=getLogs&address={P}&fromBlock=0&toBlock=99999999999&page=1&offset=1000&apikey={K}")
print("etherscan", r.get("status"), r.get("message"), str(r.get("result"))[:160] if not isinstance(r.get("result"), list) else len(r["result"]), r.get("exc", ""))
A = os.environ.get("ALCHEMY_API_KEY", ""); U = f"https://bnb-mainnet.g.alchemy.com/v2/{A}"
b = get(U, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})
print("alchemy bloque", str(b)[:120].replace(A, "***"))
if "result" in b:
    n = int(b["result"], 16)
    for rg in (500, 5000, 100000, 2000000):
        r = get(U, {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [{"address": P, "fromBlock": hex(n - 20000000), "toBlock": hex(n - 20000000 + rg)}]})
        print("alchemy rango", rg, (len(r["result"]) if "result" in r else str(r)[:160]).__str__().replace(A, "***"))
