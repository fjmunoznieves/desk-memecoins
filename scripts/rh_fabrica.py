"""Fran 31-dic: ¿de qué plataforma (fábrica) sale cada token RH de W/W-R? Mint = Transfer desde 0x0; to de esa tx = fábrica."""
import json,urllib.request,csv,time
U="https://rpc.mainnet.chain.robinhood.com"; TR="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"; Z="0x"+"0"*64
def rpc(m,p):
    for i in range(8):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request(U,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-estudio"}),timeout=60))
            if "result" in r: return r["result"]
            if "error" in r and "range" in str(r["error"]).lower(): return None
        except Exception: pass
        time.sleep(2*(i+1))
head=int(rpc("eth_blockNumber",[]),16); C={}
def ts(b):
    if b not in C: C[b]=int(rpc("eth_getBlockByNumber",[hex(b),False])["timestamp"],16)
    return C[b]
def blk(t):
    lo,hi=1,head
    while lo<hi:
        m=(lo+hi)//2
        if ts(m)<t: lo=m+1
        else: hi=m
    return lo
o=open("/tmp/rh_fabrica.tsv","w"); o.write("regla\ttoken\tusd20\tfabrica\tcreador\n"); vis=set()
for f in ("datos/estudios/quien/wr_cadena_robinhood.tsv",):
    for r in csv.DictReader(open(f),delimiter="\t"):
        k=(r["regla"],r["token"])
        if k in vis: continue
        vis.add(k)
        try:
            te=int(float(r["t_entrada"])); b=blk(te); a=max(1,b-int(48*3600/0.25)); fab=cre=""
            s=a
            while s<=b and not fab:
                e=min(b,s+49999); L=rpc("eth_getLogs",[{"address":r["token"],"fromBlock":hex(s),"toBlock":hex(e),"topics":[TR,Z]}]) or []
                if L:
                    tx=rpc("eth_getTransactionByHash",[L[0]["transactionHash"]]); fab=tx.get("to") or "creacion"; cre=tx.get("from")
                s=e+1
            o.write(f"{r['regla']}\t{r['token']}\t{r['usd20']}\t{fab or 'no hallada'}\t{cre}\n"); o.flush()
        except Exception as e: print("err",r["token"],e,flush=True)
print("listo")
