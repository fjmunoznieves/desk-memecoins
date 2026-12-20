import csv,gzip,json,sys
csv.field_size_limit(10**9)
D=sys.argv[1]
c=json.load(gzip.open(D+"/datos/estudios/medicion_w/velas.json.gz"))
W=[r for r in csv.DictReader(open(D+"/datos/frente_w.tsv"),delimiter="\t")]
def sim(v,ts,piso):
    post=sorted(tuple(x) for x in v if x[0]>=ts and x[0]<=ts+86400)
    if len(post)<3 or not post[0][4] or post[0][0]-ts>300: return None
    p=post[0][4]
    for j in range(1,len(post)):
        cc=post[j][4]; nx=post[j+1][1] if j+1<len(post) else cc
        if cc>=2*p or cc<piso*p: return min(cc,nx)/p, cc>=2*p
    return post[-1][4]/p, False
f=lambda x:f"{x:+.1f}"
for cad in ("bsc","solana"):
    out={0.65:[],0.5:[]}; nn=0
    for r in W:
        if r["cadena"]!=cad: continue
        if r["estado"].startswith("sin datos"):
            for k in out: out[k].append((-20,False,int(r["ts"]))); continue
        if r["estado"]!="medido" or r["token"] not in c: continue
        a=sim(c[r["token"]]["v"],int(r["ts"]),0.65); b=sim(c[r["token"]]["v"],int(r["ts"]),0.5)
        if a is None or b is None: continue
        nn+=1
        out[0.65].append((20*a[0]*0.94-20,a[1],int(r["ts"]))); out[0.5].append((20*b[0]*0.94-20,b[1],int(r["ts"])))
    for k,L in out.items():
        L.sort(key=lambda x:x[2]); u=[x[0] for x in L]; n=len(u); h=n//2
        print(cad,"piso",int((1-k)*100),"n",n,"acierto %.0f%%"%(100*sum(x[1] for x in L)/n),"gan",f(sum(x for x in u if x>0)),"pérd",f(sum(x for x in u if x<0)),"neto",f(sum(u)),"s3",f(sum(sorted(u,reverse=True)[3:])),"mitades",f(sum(u[:h])),f(sum(u[h:])))
