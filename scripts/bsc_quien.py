import json,urllib.request,csv,random,datetime as D,concurrent.futures as F,collections,sys
def rpc(m,p):
    for i in range(5):
        try:
            q=urllib.request.Request("https://bsc-dataseed.bnbchain.org",data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json"})
            r=json.load(urllib.request.urlopen(q,timeout=40))
            if "result" in r: return r["result"]
        except Exception: pass
head=int(rpc("eth_blockNumber",[]),16)
cache={}
def ts(b):
    if b not in cache: cache[b]=int(rpc("eth_getBlockByNumber",[hex(b),False])["timestamp"],16)
    return cache[b]
def blk(t):
    lo,hi=head-2000000,head
    while lo<hi:
        m=(lo+hi)//2
        if ts(m)<t: lo=m+1
        else: hi=m
    return lo
R=[r for r in csv.DictReader(open(sys.argv[1]),delimiter="\t") if r.get("sombra_filtro")=="si" and r["estado"]=="cerrada"]
import threading
LK=threading.Lock()
out=open(sys.argv[2],"w"); out.write("t\ttoken\tusd20\tmotivo\tcot5\tswaps_min1\tvia_grupo\tvia_pancake\tbill_distintas\tburn_s\tswaps_post\tpost_externos\n")
def uno(r):
  try:
      t=int(D.datetime.strptime(r["t_senal_utc"],"%Y-%m-%d %H:%M:%S").replace(tzinfo=D.timezone.utc).timestamp())
      c=blk(t); par=r["par"].lower()
      with F.ThreadPoolExecutor(8) as ex: recs=list(ex.map(lambda k:(k,rpc("eth_getBlockReceipts",[hex(k)])),range(c-140,c+60)))
      ev=[]
      for k,rs in recs:
          for x in rs or []:
              for lg in x["logs"]:
                  if lg["address"].lower()==par and lg["topics"][0][:10] in("0xd78ad95f","0xdccd412f"):
                      ev.append((k-c,"B" if lg["topics"][0].startswith("0xdccd412f") else "S",x["from"].lower(),(x["to"] or "").lower()))
      pre=[e for e in ev if e[1]=="S" and e[0]<=0]
      grupo=sum(1 for e in pre if e[3].startswith("0xcc856ec1"))
      panc=sum(1 for e in pre if e[3].startswith("0x10ed43c7"))
      burn=[e[0] for e in ev if e[1]=="B"]
      post=[e for e in ev if e[1]=="S" and e[0]>0]
      pext=sum(1 for e in post if not e[3].startswith("0xcc856ec1"))
      with LK: out.write(f"{r['t_senal_utc']}\t{r['contrato']}\t{r['usd20']}\t{r['motivo']}\t{r['cot_usd5']}\t{len(pre)}\t{grupo}\t{panc}\t{len(set(e[2] for e in pre))}\t{burn[0]*0.45 if burn else ''}\t{len(post)}\t{pext}\n"); out.flush()

  except Exception as e: print("err",r['contrato'],e)
with F.ThreadPoolExecutor(4) as P: list(P.map(uno,R))
