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
R=[r for r in csv.DictReader(open(sys.argv[1]),delimiter="\t") if r["estado"]=="cerrada"]
SH=int(os.environ.get("SHARD","0")); NS=int(os.environ.get("NSH","1")); R=R[SH::NS]
if len(sys.argv)>3: R=R[:int(sys.argv[3])]
BJ=open(sys.argv[2]+".jsonl","w")
LK=threading.Lock(); out=open(sys.argv[2],"w")
out.write("t\tcontrato\tpool\tmotivo\tusd20\tswaps_pre\tfrom_pre\tto_pre\tswaps_post\tfrom_post\tnuevos_post\ttop_to\n")
def uno(r):
  try:
    t=int(D.datetime.strptime(r["t_senal_utc"],"%Y-%m-%d %H:%M:%S").replace(tzinfo=D.timezone.utc).timestamp())
    a=blk(t-90); c=blk(t); b=blk(t+1200)
    if os.environ.get('DEBUG'): print('bloques',r['contrato'],r['pool'],a,c,b,ts(c),t,flush=True)
    L=[]
    s=a
    while s<=b:
        e=min(b,s+9999); L+=rpc("eth_getLogs",[{"address":PM,"fromBlock":hex(s),"toBlock":hex(e),"topics":[SWAP,r["pool"]]}]) or []; s=e+1
    if os.environ.get('DEBUG'): print('swaps',len(L),flush=True)
    hs=sorted({x["transactionHash"] for x in L})
    txs={}
    for k in range(0,len(hs),20):
        txs.update(lote(hs[k:k+20]))
    pre=[x for x in L if int(x["blockNumber"],16)<=c]; post=[x for x in L if int(x["blockNumber"],16)>c]
    fp={txs[x["transactionHash"]]["from"].lower() for x in pre}; tp=collections.Counter((txs[x["transactionHash"]]["to"] or "").lower() for x in pre+post)
    fo={txs[x["transactionHash"]]["from"].lower() for x in post}
    with LK:
        BJ.write(json.dumps({'c':r['contrato'],'pre':sorted(fp),'post':sorted(fo)})+'\n'); BJ.flush()
        out.write(f"{r['t_senal_utc']}\t{r['contrato']}\t{r['pool']}\t{r['motivo']}\t{r['usd20']}\t{len(pre)}\t{len(fp)}\t{len({(txs[x['transactionHash']]['to'] or '').lower() for x in pre})}\t{len(post)}\t{len(fo)}\t{len(fo-fp)}\t{tp.most_common(1)[0][0] if tp else ''}:{tp.most_common(1)[0][1] if tp else 0}\n"); out.flush()
  except Exception as e: print("err",r["contrato"],e,flush=True)
with F.ThreadPoolExecutor(2) as P: list(P.map(uno,R))
