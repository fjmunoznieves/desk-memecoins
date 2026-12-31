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
corte=D.datetime(2026,12,21,tzinfo=D.UTC).timestamp()
def st(u):
    if not u: return (0,0,0,0,0,0)
    s=sorted(u); h=len(u)//2
    return (len(u),round(sum(u),1),round(sum(s[:-3]) if len(u)>3 else 0,1),round(sum(u[:h]),1),round(sum(u[h:]),1),round(sum(x for x in u if x>0),1))
res=[]
for cad in ("solana","bsc","robinhood"):
    X=sorted([x for x in P if x["cad"]==cad],key=lambda x:x["ts"])
    best=None
    for cut,tp,piso,mcmax in itertools.product((0,.15,.2,.25,.32,.4,.5),(1.3,1.5,2,3,5),(.5,.65,.75,.85),(1e5,3e5,1e6,1e9)):
        tr=[sim(x,tp,piso) for x in X if x["ts"]<corte and x["p"]>=cut and x["mc"]<=mcmax]; tr=[u for u in tr if u is not None]
        if len(tr)<30: continue
        a=st(tr)
        if a[2]>0 and a[3]>0 and a[4]>0 and (best is None or a[2]>best[1][2]): best=((cut,tp,piso,mcmax),a)
    actual=st([u for u in (sim(x,2,.65) for x in X if x["ts"]>=corte and x["p"]>=.32) if u is not None])
    if best:
        (cut,tp,piso,mcmax),a=best
        te=[u for u in (sim(x,tp,piso) for x in X if x["ts"]>=corte and x["p"]>=cut and x["mc"]<=mcmax) if u is not None]
        print(cad,"mejor en 3-20 dic: corte",cut,"TP",tp,"piso",piso,"MC max",mcmax,"| aprendizaje n,neto,s3,m1,m2,gan",a,"| PRUEBA 21-31",st(te),"| W actual en prueba",actual)
    else: print(cad,"ninguna combinación pasa en aprendizaje | W actual prueba",actual)
print("---- sensibilidad en PRUEBA 21-31 (parámetros fijos del aprendizaje)")
def sim2(x,tp,piso,cost,pes):
    pa,op=x["path"],x["op"]
    for j in range(1,len(pa)):
        cc=pa[j]; nx=op[j+1] if j+1<len(pa) else cc; nc=pa[j+1] if j+1<len(pa) else cc
        if cc>50: return None
        if cc>=tp or cc<piso:
            px=min(cc,nx,nc) if pes else min(cc,nx)
            return 20*px*(1-cost)-20
    return 20*pa[-1]*(1-cost)-20
for cad,cut,tp,piso,mcm in (("solana",.2,5,.85,1e9),("bsc",.25,5,.85,1e9),("robinhood",0,5,.5,1e5)):
    X=[x for x in P if x["cad"]==cad and x["ts"]>=corte and x["p"]>=cut and x["mc"]<=mcm]; X.sort(key=lambda x:x["ts"])
    for cost in (.06,.12):
        for pes in (0,1):
            u=[v for v in (sim2(x,tp,piso,cost,pes) for x in X) if v is not None]
            print(cad,"costo",cost,"pesimista" if pes else "realista",st(u),"pierden",round(sum(v for v in u if v<0),1))
