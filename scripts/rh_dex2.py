"""Sonda 2 Robinhood (21-dic): dirección del PoolManager v4 (emisor de Swap con el id de pool) y rango máximo de eth_getLogs con filtro de dirección."""
import json,urllib.request,time
U="https://rpc.mainnet.chain.robinhood.com"
def rpc(m,p):
    for i in range(6):
        try:
            q=urllib.request.Request(U,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-scan"})
            return json.load(urllib.request.urlopen(q,timeout=60))
        except Exception as e: print("reintento",str(e)[:80]); time.sleep(5*(i+1))
    return {}
SWAP4="0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
ids=["0xfd5ab63933cadc08bc4a0850d203bc0fbe4bfcd536ce7707c01a7cd6b1ba229b","0x00ac720e5936f70342ecb6062138ee5bf906fe82ea5729ec134e04bc3f80a53a","0xed886071e514475f2edca7d5e4053bce4fedf759897f4161bd7bc773f6e33cb9"]
lat=int(rpc("eth_blockNumber",[])["result"],16)
for pid in ids:
    r=rpc("eth_getLogs",[{"fromBlock":hex(lat-200000),"toBlock":hex(lat),"topics":[SWAP4,pid]}])
    L=r.get("result") or []; print("swap v4",pid[:12],"logs",len(L),"emisor",{x["address"] for x in L[:20]}, r.get("error"))
    time.sleep(2)
PAIR="0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
for fab in ("0x8bceaa40b9acdfaedf85adf4ff01f5ad6517937f","0x1f7d7550b1b028f7571e69a784071f0205fd2efa"):
    for rng in (100000,1000000,10000000):
        r=rpc("eth_getLogs",[{"address":fab,"fromBlock":hex(lat-rng),"toBlock":hex(lat),"topics":[PAIR]}])
        print("fabrica",fab[:10],"rango",rng,"logs",len(r.get("result") or []),r.get("error")); time.sleep(3)
