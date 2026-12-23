"""Sonda 23-dic: RPC BSC gratis SIN cuenta, ¿dan eth_getLogs histórico (~150 días atrás) por rango? Solo lectura."""
import json, urllib.request, time
P = "0xd0f1a2a0334235a56958c9f1f3670379e06f1211"
URLS = ["https://bsc-rpc.publicnode.com", "https://bsc.blockpi.network/v1/rpc/public", "https://bsc-mainnet.public.blastapi.io",
 "https://rpc.ankr.com/bsc", "https://bsc.meowrpc.com", "https://binance.llamarpc.com", "https://bsc-pokt.nodies.app",
 "https://endpoints.omniatech.io/v1/bsc/mainnet/public", "https://rpc-bsc.48.club", "https://bsc.drpc.org",
 "https://api.zan.top/bsc-mainnet", "https://bnb.api.onfinality.io/public", "https://bsc.rpc.blxrbdn.com",
 "https://bsc-mainnet.nodereal.io/v1/64a9df0874fb4a93b9d0a3849de012d3", "https://bsc.publicnode.com",
 "https://1rpc.io/bnb", "https://bsc-dataseed1.bnbchain.org", "https://bsc-dataseed1.defibit.io", "https://bsc-dataseed1.ninicoin.io",
 "https://bscrpc.com", "https://bsc.therpc.io", "https://bsc.nodereal.io", "https://koge-rpc-bsc.48.club", "https://bsc.rpc.subquery.network/public",
 "https://public-bsc-mainnet.fastnode.io", "https://bnb.rpc.subquery.network/public", "https://bsc-mainnet.gateway.tatum.io"]
def get(u, d):
    t = time.time()
    try:
        q = urllib.request.Request(u, data=json.dumps(d).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
        return json.load(urllib.request.urlopen(q, timeout=30)), round(time.time() - t, 1)
    except Exception as e: return {"exc": str(e)[:90]}, round(time.time() - t, 1)
for U in URLS:
    b, s = get(U, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})
    if "result" not in b: print("NO", U, str(b)[:110]); continue
    n = int(b["result"], 16); out = []
    for atras, rg in ((28_000_000, 1000), (28_000_000, 10000), (28_000_000, 50000), (5_000_000, 50000)):
        r, s = get(U, {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [{"address": P, "fromBlock": hex(n - atras), "toBlock": hex(n - atras + rg)}]})
        out.append(f"{atras//1000000}M/{rg}:" + (f"ok{len(r['result'])}({s}s)" if "result" in r else str(r.get('error', r))[:70]))
    print("SI" if any(":ok" in o for o in out) else "--", U, n, " | ".join(out))
