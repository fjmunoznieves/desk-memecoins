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

import json,collections
DS=set(json.load(open("__DSF__")))
TOK={t for t in first if t.lower() in DS}
S=collections.defaultdict(list)
for f in ("datos/universo_escaneos.tsv","datos/universo_ligero.tsv","datos/universo_ligero_1.tsv"):
    for r in csv.DictReader(open(f),delimiter="\t"):
        if r["token"] in TOK: S[r["token"]].append(r)
def num(s):
    try: return float(s)
    except: return None
def entrada(t,ts):
    c=cache.get(t); v=lim(sorted(tuple(x) for x in c["v"])); post=[x for x in v if ts<=x[0]<=ts+86400]
    if len(post)<3 or not post[0][4]: return None
    return dict(path=[x[4]/post[0][4] for x in post],op=[x[1]/post[0][4] for x in post])
R=collections.defaultdict(list)
for t in TOK:
    r0=first[t]; t0=int(r0["ts"]); cad=r0["cadena"]
    if not cache.get(t): continue
    filas=sorted({int(r["ts"]):r for r in S[t] if t0<=int(r["ts"])<=t0+86400}.items())
    if not filas: continue
    mc0=num(filas[0][1]["mc"]) or num(r0["mc"])
    reglas={"A tranquilos 1.a vista":None,"B tranquilos en cualquier vista":None,"C 2.a+ vista MC>=2x":None,"D 2.a+ vista MC>=1,5x y edad<3h":None,"E 2.a+ vista tranquilo y MC>=1,5x":None}
    for i,(ts,r) in enumerate(filas):
        v5=num(r["v5"]); mc=num(r["mc"]); ed=num(r["edad_h"])
        if i==0 and v5 is not None and v5<4721 and reglas["A tranquilos 1.a vista"] is None: reglas["A tranquilos 1.a vista"]=ts
        if v5 is not None and v5<4721 and reglas["B tranquilos en cualquier vista"] is None: reglas["B tranquilos en cualquier vista"]=ts
        if i>0 and mc and mc0 and mc>=2*mc0 and reglas["C 2.a+ vista MC>=2x"] is None: reglas["C 2.a+ vista MC>=2x"]=ts
        if i>0 and mc and mc0 and mc>=1.5*mc0 and ed is not None and ed<3 and reglas["D 2.a+ vista MC>=1,5x y edad<3h"] is None: reglas["D 2.a+ vista MC>=1,5x y edad<3h"]=ts
        if i>0 and mc and mc0 and mc>=1.5*mc0 and v5 is not None and v5<4721 and reglas["E 2.a+ vista tranquilo y MC>=1,5x"] is None: reglas["E 2.a+ vista tranquilo y MC>=1,5x"]=ts
    for k,ts in reglas.items():
        if ts is None: continue
        x=entrada(t,ts)
        if not x: continue
        for tp,piso in ((2,.65),(3,.5)):
            u=sim(x,tp,piso)
            if u is not None: R[(k,tp,ts>=corte)].append((u,cad,t))
nv=sum(1 for t in TOK if len({r['ts'] for r in S[t]})>1); print("tokens reales",len(TOK),"vistos 2+ veces",nv)
for k in sorted({k for k,_,_ in R}):
  for tp in (2,3):
    a=[u for u,_,_ in R[(k,tp,False)]]; b=[u for u,_,_ in R[(k,tp,True)]]
    pc={c:round(sum(u for u,cc,_ in R[(k,tp,True)] if cc==c),1) for c in ("solana","bsc","robinhood")}
    print(k,f"TP{tp}","APRENDE",st(a),"PRUEBA",st(b),pc)
