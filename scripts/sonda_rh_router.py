"""Sonda SOLO LECTURA (27-dic): qué contratos usan los swaps de Uniswap v4 en Robinhood (router, selector, Permit2),
para armar el módulo de compra/venta del bot en papel. No firma nada."""
import json, urllib.request, collections
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SW = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def rpc(m, p):
    q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                               headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
    return json.load(urllib.request.urlopen(q, timeout=30)).get("result")
b = int(rpc("eth_blockNumber", []), 16)
L = rpc("eth_getLogs", [{"address": PM, "topics": [SW], "fromBlock": hex(b - 4000), "toBlock": hex(b)}]) or []
C = collections.Counter(); S = collections.Counter(); ej = {}
for x in L[:200]:
    t = rpc("eth_getTransactionByHash", [x["transactionHash"]])
    k = (t["to"], t["input"][:10]); C[k] += 1; ej.setdefault(k, t)
out = {"bloque": b, "swaps": len(L), "to_selector": [[a, s, n] for (a, s), n in C.most_common(12)]}
for (a, s), n in C.most_common(4):
    t = ej[(a, s)]; out.setdefault("ejemplos", []).append({"to": a, "sel": s, "n": n, "hash": t["hash"], "value": t["value"],
        "input": t["input"][:3000], "codigo_bytes": (len(rpc("eth_getCode", [a, "latest"]) or "0x") - 2) // 2})
P2 = "0x000000000022D473030F116dDEE9F6B43aC78BA3"
out["permit2_bytes"] = (len(rpc("eth_getCode", [P2, "latest"]) or "0x") - 2) // 2
json.dump(out, open("datos/estudios/rh_bot/sonda_router.json", "w"), indent=1)
print(json.dumps(out)[:3000])
