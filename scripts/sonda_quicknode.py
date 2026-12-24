import os,json,time,urllib.request
U=os.environ.get("BSC_RPC_URL","").strip()
if not U: print("SIN SECRETO BSC_RPC_URL"); raise SystemExit(1)
import re
esq=U.split("://")[0] if "://" in U else "(sin esquema)"
print("formato: esquema",esq,"| largo",len(U),"| termina en quiknode.pro/..." if "quiknode.pro" in U else "| no contiene quiknode.pro","| espacios",bool(re.search(r"\s",U)))
if U.startswith("wss://"): U="https://"+U[6:]
elif "://" not in U: U="https://"+U
F="0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73"
T="0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
def rpc(m,p):
    r=urllib.request.Request(U,json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),{"Content-Type":"application/json","User-Agent":"desk-estudio"})
    return json.load(urllib.request.urlopen(r,timeout=60))
b=int(rpc("eth_blockNumber",[])["result"],16); print("bloque actual",b)
for n in (5,10,50,100,500,1000,5000,10000):
    for edad,lab in ((0,"reciente"),(864000,"hace 30 d")):
        hi=b-edad; t=time.time()
        try:
            y=rpc("eth_getLogs",[{"address":F,"topics":[T],"fromBlock":hex(hi-n+1),"toBlock":hex(hi)}])
            out=("ok %d logs"%len(y["result"])) if "result" in y else ("error "+str(y.get("error"))[:120])
        except Exception as e: out="EXC "+str(e)[:120].replace(U,"<url>")
        print("rango",n,lab,out,round(time.time()-t,1),"s")
        time.sleep(0.3)
