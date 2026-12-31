"""Fran 31-dic: ¿el creador retira liquidez al entrar nosotros? RH v4: eventos del PoolManager con topic1=poolId
desde la entrada -5 min hasta +60 min. Swap = 0x40e9cecb...; el resto (ModifyLiquidity) se decodifica: liquidityDelta = palabra 3."""
import json,urllib.request,csv,time,os
U="https://rpc.mainnet.chain.robinhood.com"; PM="0x8366a39cc670b4001a1121b8f6a443a643e40951"
SW="0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def rpc(m,p):
    for i in range(8):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request(U,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-estudio"}),timeout=60))
            if "result" in r: return r["result"]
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
o=open("/tmp/rh_retiro.tsv","w"); o.write("regla\ttoken\tt_entrada\tusd20\tagrega\tretira\tmin_1er_retiro\tretiro_total_pct\n")
for r in csv.DictReader(open("datos/estudios/quien/wr_sin_datos.tsv"),delimiter="\t"):
    if r["cadena"]!="robinhood" or len(r["pool"])!=66: continue
    try:
        te=int(float(r["t_entrada"])); a,b=blk(te-300),blk(te+3600); L=[]; s=a
        while s<=b:
            e=min(b,s+4999); L+=rpc("eth_getLogs",[{"address":PM,"fromBlock":hex(s),"toBlock":hex(e),"topics":[None,r["pool"].lower()]}]) or []; s=e+1
        add=ret=0; m1=""; liq_add=0; liq_ret=0
        for x in L:
            if x["topics"][0]==SW: continue
            d=x["data"][2:]; 
            if len(d)<256: continue
            v=int(d[128:192],16); v=v-2**256 if v>=2**255 else v
            if v>0: add+=1; liq_add+=v
            elif v<0:
                ret+=1; liq_ret+=-v
                if not m1: m1=round((ts(int(x["blockNumber"],16))-te)/60,1)
        pct=round(100*liq_ret/liq_add,1) if liq_add else ""
        o.write(f"{r['regla']}\t{r['token']}\t{te}\t{r['usd20']}\t{add}\t{ret}\t{m1}\t{pct}\n"); o.flush()
    except Exception as e: print("err",r["token"],e,flush=True)
print("listo")
