import json,urllib.request,time,os,csv,sys,datetime as D,concurrent.futures as F,collections,threading
U="https://rpc.mainnet.chain.robinhood.com"
PM="0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP="0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def rpc(m,p):
    for i in range(6):
        try:
            q=urllib.request.Request(U,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-estudio"})
            r=json.load(urllib.request.urlopen(q,timeout=40))
            if "result" in r: return r["result"]
        except Exception as e:
            if os.environ.get('DEBUG'): print('rpc',m,e,flush=True)
        time.sleep(1.5*(i+1))
def lote(hs):
    for i in range(8):
        try:
            body=[{"jsonrpc":"2.0","id":j,"method":"eth_getTransactionByHash","params":[h]} for j,h in enumerate(hs)]
            q=urllib.request.Request(U,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","User-Agent":"desk-estudio"})
            r=json.load(urllib.request.urlopen(q,timeout=60))
            d={hs[x["id"]]:x["result"] for x in r if x.get("result")}
            if len(d)==len(hs): time.sleep(0.5); return d
        except Exception as e:
            if os.environ.get('DEBUG'): print('lote',e,flush=True)
        time.sleep(3*(i+1))
    raise Exception("lote incompleto")
head=int(rpc("eth_blockNumber",[]),16); cache={}
def ts(b):
    if b not in cache: cache[b]=int(rpc("eth_getBlockByNumber",[hex(b),False])["timestamp"],16)
    return cache[b]
def blk(t):
    lo,hi=1,head
    while lo<hi:
        m=(lo+hi)//2
        if ts(m)<t: lo=m+1
        else: hi=m
    return lo

EXT=set(json.load(open("datos/estudios/quien/rh_ext.json")))
R=[r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"),delimiter="\t") if r["estado"]=="cerrada" and r["contrato"] in EXT]
out=open("datos/estudios/quien/rh_salidas.tsv","w"); LK=threading.Lock()
out.write("t\tcontrato\tmotivo\tusd20\t"+"\t".join(f"m{n}" for n in range(1,21))+"\n")
def uno(r):
  try:
    t=int(D.datetime.strptime(r["t_senal_utc"],"%Y-%m-%d %H:%M:%S").replace(tzinfo=D.timezone.utc).timestamp())
    c=blk(t); b=blk(t+1260); tok=r["contrato"].lower()
    L=[]; s=c
    while s<=b:
        e=min(b,s+9999); L+=rpc("eth_getLogs",[{"address":PM,"fromBlock":hex(s),"toBlock":hex(e),"topics":[SWAP,r["pool"]]}]) or []; s=e+1
    if not L: raise Exception("sin swaps")
    tc=ts(c); spb=(ts(b)-tc)/max(1,b-c)
    pts=[]
    for x in L:
        d=x["data"][2:]; sp=int(d[128:192],16)
        P=(sp/2**96)**2
        if P<=0: continue
        # moneda0 < moneda1 por dirección; ETH nativo 0x0 siempre es moneda0
        pts.append((int(x["blockNumber"],16), P))
    pr=float(r["p_entrada"] or 0)
    import math
    if pr>0 and abs(math.log(pts[0][1]/pr))<abs(math.log((1/pts[0][1])/pr)): pass
    else: pts=[(bb,1/p) for bb,p in pts]
    pe=pts[0][1]; ms=[]
    for n in range(1,21):
        lim=c+int(n*60/spb); q=[p for bb,p in pts if bb<=lim]
        ms.append(round(q[-1]/pe,4) if q else "")
    with LK: out.write(f"{r['t_senal_utc']}\t{r['contrato']}\t{r['motivo']}\t{r['usd20']}\t"+"\t".join(map(str,ms))+"\n"); out.flush()
  except Exception as e: print("err",r["contrato"],e,flush=True)
with F.ThreadPoolExecutor(2) as P: list(P.map(uno,R))
print("listo")
