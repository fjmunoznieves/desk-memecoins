exec(open("scripts/w_ajuste_31dic.py").read().split('res=[]')[0])
import json,urllib.request,time,itertools
DS=set()
for cad in ("solana","bsc","robinhood"):
    ts=list({x["t"] for x in P if x["cad"]==cad})
    for i in range(0,len(ts),25):
        for k in range(4):
            try:
                for p in json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.dexscreener.com/tokens/v1/{cad}/"+",".join(ts[i:i+25]),headers={"User-Agent":"desk-scan"}),timeout=40)): DS.add(p["baseToken"]["address"].lower())
                break
            except Exception: time.sleep(3)
        time.sleep(.25)
json.dump(sorted(DS),open("../ds_pob.json","w"))
P=[x for x in P if x["t"].lower() in DS]
print("reales",{c:sum(x['cad']==c for x in P) for c in ('solana','bsc','robinhood')})
for cad in ("solana","bsc","robinhood"):
    X=sorted([x for x in P if x["cad"]==cad],key=lambda x:x["ts"]); best=None
    for cut,tp,piso,mcmax in itertools.product((0,.15,.2,.25,.32,.4,.5),(1.3,1.5,2,3,5),(.5,.65,.75,.85),(1e5,3e5,1e6,1e9)):
        tr=[u for u in (sim(x,tp,piso) for x in X if x["ts"]<corte and x["p"]>=cut and x["mc"]<=mcmax) if u is not None]
        if len(tr)<25: continue
        a=st(tr)
        if a[2]>0 and a[3]>0 and a[4]>0 and (best is None or a[2]>best[1][2]): best=((cut,tp,piso,mcmax),a)
    act=st([u for u in (sim(x,2,.65) for x in X if x["ts"]>=corte and x["p"]>=.32) if u is not None])
    if best:
        (cut,tp,piso,mcmax),a=best
        te=[u for u in (sim(x,tp,piso) for x in X if x["ts"]>=corte and x["p"]>=cut and x["mc"]<=mcmax) if u is not None]
        print(cad,"corte",cut,"TP",tp,"piso",piso,"MC",mcmax,"| APRENDE n,neto,s3,m1,m2,gan",a,"| PRUEBA",st(te),"| W actual prueba",act)
    else: print(cad,"ninguna combinación pasa en aprendizaje | W actual prueba",act)
