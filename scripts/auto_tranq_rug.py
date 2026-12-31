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
print("\n== TRANQUILOS con rugs: pump sin par hoy y EVM sin par (granja o rug, peor caso -20 sin velas) ==")
DS=set(json.load(open("__DSF__")))
U={}
for f in ("datos/universo_escaneos.tsv","datos/universo_ligero.tsv","datos/universo_ligero_1.tsv"):
    for r in csv.DictReader(open(f),delimiter="\t"):
        if r["token"] in first: U[(r["token"],r["ts"])]=r
Pi={x["t"]:x for x in P}
for per,g in (("APRENDE",lambda ts:ts<corte),("PRUEBA",lambda ts:ts>=corte)):
  for cad in ("solana","bsc","robinhood","todas"):
    real=[];rug=[]
    for t,r in first.items():
        if cad!="todas" and r["cadena"]!=cad: continue
        ts=int(r["ts"])
        if not g(ts): continue
        u=U.get((t,r["ts"]))
        try: v5=float(u["v5"])
        except: continue
        if v5>=4721: continue
        x=Pi.get(t); v=sim(x,3,.5) if x else None
        if t.lower() in DS: real.append(v if v is not None else -20)
        elif (r["cadena"]!="solana") or t.endswith("pump"): rug.append(v if v is not None else -20)
    print(per,cad,"reales",len(real),round(sum(real),1),"| pump sin par hoy (rug/borrado)",len(rug),round(sum(rug),1),"| JUNTOS",len(real)+len(rug),round(sum(real)+sum(rug),1))
