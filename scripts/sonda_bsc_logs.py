"""Sonda (24-dic): qué RPC públicos gratis de BSC (sin cuenta) responden eth_getLogs de la fábrica PancakeSwap V2. Solo lectura."""
import json, urllib.request, time
FAB = "0xca143ce32fe78f1f7019d7d551a6402fc5350c73"; TOPIC = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
U = ["https://bsc.drpc.org", "https://1rpc.io/bnb", "https://bsc-mainnet.public.blastapi.io", "https://bsc.meowrpc.com", "https://bsc.blockrazor.xyz",
     "https://bsc-pokt.nodies.app", "https://bnb.api.onfinality.io/public", "https://bsc.rpc.blxrbdn.com", "https://binance.nodereal.io", "https://bsc-dataseed1.ninicoin.io",
     "https://endpoints.omniatech.io/v1/bsc/mainnet/public", "https://bsc.therpc.io", "https://rpc-bsc.48.club", "https://0.48.club", "https://bsc-rpc.publicnode.com",
     "https://bsc.api.onfinality.io/public", "https://public-bsc.nownodes.io", "https://bsc.nodereal.io", "https://bscrpc.com", "https://bsc-mainnet.rpcfast.com"]
def call(u, m, p):
    t = time.time()
    try:
        q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
        r = json.load(urllib.request.urlopen(q, timeout=25)); return r, time.time() - t
    except Exception as e: return {"exc": str(e)[:90]}, time.time() - t
for u in U:
    r, _ = call(u, "eth_blockNumber", [])
    if "result" not in r: print("NO", u, str(r)[:120], flush=True); continue
    b = int(r["result"], 16)
    for ago, rng in ((2_000_000, 1000), (2_000_000, 5000), (5_000_000, 5000)):
        a = b - ago
        r, dt = call(u, "eth_getLogs", [{"address": FAB, "topics": [TOPIC], "fromBlock": hex(a), "toBlock": hex(a + rng - 1)}])
        ok = "result" in r
        print("OK " if ok else "NO ", u, f"hace {ago} bloques rango {rng}:", (len(r["result"]) if ok else str(r.get("error") or r.get("exc"))[:110]), f"{dt:.1f}s", flush=True)
