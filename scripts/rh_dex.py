"""Sonda Robinhood (21-dic): DEX de los pools conocidos (GT), factory() de pares 42 hex, soporte eth_getLogs del RPC."""
import json,urllib.request,time
U="https://rpc.mainnet.chain.robinhood.com"
def rpc(m,p):
    q=urllib.request.Request(U,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-scan"})
    return json.load(urllib.request.urlopen(q,timeout=40))
def gt(u):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"Accept":"application/json","User-Agent":"desk"}),timeout=30))
    except Exception as e: return {"err":str(e)}
P=[l.strip() for l in open("datos/estudios/rh_pools_sonda.txt") if l.strip()]
print("dexes", [x["id"] for x in gt("https://api.geckoterminal.com/api/v2/networks/robinhood/dexes").get("data",[])])
for p in P:
    d=gt(f"https://api.geckoterminal.com/api/v2/networks/robinhood/pools/{p}"); time.sleep(2.2)
    dex=((d.get("data") or {}).get("relationships") or {}).get("dex",{}).get("data",{}).get("id")
    cr=((d.get("data") or {}).get("attributes") or {}).get("pool_created_at")
    fac=None
    if len(p)==42:
        r=rpc("eth_call",[{"to":p,"data":"0xc45a0155"},"latest"]); fac=r.get("result") or r.get("error")
    print(p, dex, cr, "factory", fac)
lat=int(rpc("eth_blockNumber",[])["result"],16)
for rng in (1000,10000,100000):
    r=rpc("eth_getLogs",[{"fromBlock":hex(lat-rng),"toBlock":hex(lat),"topics":[]}])
    print("getLogs rango",rng, "ok" if "result" in r else r.get("error"), len(r.get("result") or []))
