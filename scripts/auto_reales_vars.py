import csv,json,gzip,itertools,datetime as D
csv.field_size_limit(10**9)
cache=json.load(gzip.open("datos/estudios/medicion_w/velas.json.gz"))
E=list(csv.DictReader(open("datos/frente_w_evaluados.tsv"),delimiter="\t"))
first={}
for r in E:
    if r["poblacion"]=="1" and r["token"] not in first: first[r["token"]]=r
def lim(v):
    o=[]
    for i,c in enumerate(v):
        if i and i+1<len(v) and c[4]>10*v[i-1][4] and v[i+1][4]<0.2*c[4]: continue
        if i and i+1<len(v) and c[4]<0.1*v[i-1][4] and v[i+1][4]>5*c[4]: continue
        o.append(c)
    return o
P=[]
for t,r in first.items():
    c=cache.get(t)
    if not c or not r["puntaje"]: continue
    ts=int(r["ts"]); v=lim(sorted(tuple(x) for x in c["v"])); post=[x for x in v if ts<=x[0]<=ts+86400]
    if len(post)<3 or not post[0][4]: continue
    P.append(dict(t=t,cad=r["cadena"],ts=ts,p=float(r["puntaje"]),mc=float(r["mc"] or 0),path=[x[4]/post[0][4] for x in post],op=[x[1]/post[0][4] for x in post]))
def sim(x,tp,piso):
    pa,op=x["path"],x["op"]
    for j in range(1,len(pa)):
        cc=pa[j]; nx=op[j+1] if j+1<len(pa) else cc
        if cc>50: return None
        if cc>=tp: return 20*min(cc,nx)*0.94-20
        if cc<piso: return 20*min(cc,nx)*0.94-20
    return 20*pa[-1]*0.94-20
corte=__CORTE__
def st(u):
    if not u: return (0,0,0,0,0,0)
    s=sorted(u); h=len(u)//2
    return (len(u),round(sum(u),1),round(sum(s[:-3]) if len(u)>3 else 0,1),round(sum(u[:h]),1),round(sum(u[h:]),1),round(sum(x for x in u if x>0),1))

import json
DS=set(json.load(open("__DSF__")))
P=[x for x in P if x["t"].lower() in DS]
U={}
for f in ("datos/universo_escaneos.tsv","datos/universo_ligero.tsv","datos/universo_ligero_1.tsv"):
    try:
        for r in csv.DictReader(open(f),delimiter="\t"): U[(r["token"],r["ts"])]=r
    except FileNotFoundError: pass
V=["edad_h","mc","liq","v5","c5","c1","bs","holders","hold_chg1h","hold_chg5m","netos1h","organicos1h","traders1h","organic_score","top_holders"]
def num(s):
    try: return float(s)
    except: return None
for x in P:
    r=U.get((x["t"],str(x["ts"]))) or {}
    for v in V: x[v]=num(r.get(v))
    x["liqmc"]=(x["liq"]/x["mc"]) if x.get("liq") and x.get("mc") else None
    x["puntaje"]=x["p"]
print("con fila universo",sum(1 for x in P if x.get("liq") is not None),"de",len(P))
V2=V+["liqmc","puntaje"]
for cad in ("solana","bsc","robinhood","todas"):
    X=sorted([x for x in P if cad=="todas" or x["cad"]==cad],key=lambda x:x["ts"])
    for tp,piso in ((2,.65),(3,.5)):
        tr=[x for x in X if x["ts"]<corte]; te=[x for x in X if x["ts"]>=corte]
        C=[]
        for v in V2:
            xs=sorted(x[v] for x in tr if x.get(v) is not None)
            if len(xs)<40: continue
            for q in {xs[int(len(xs)*k)] for k in (.2,.33,.5,.67,.8)}:
                for op in (">=","<"):
                    f=(lambda x,v=v,q=q,op=op: x.get(v) is not None and ((x[v]>=q) if op==">=" else (x[v]<q)))
                    u=[w for w in (sim(x,tp,piso) for x in tr if f(x)) if w is not None]
                    if len(u)<25: continue
                    a=st(u)
                    if a[2]>0 and a[3]>0 and a[4]>0: C.append((a[2],v,op,q,a,f))
        C.sort(key=lambda c:-c[0])
        base=st([w for w in (sim(x,tp,piso) for x in te) if w is not None])
        print(f"\n[{cad}] TP{tp}/piso{piso} base prueba {base}")
        for s3,v,op,q,a,f in C[:4]:
            print(" ",v,op,round(q,3),"APRENDE",a,"PRUEBA",st([w for w in (sim(x,tp,piso) for x in te if f(x)) if w is not None]))
