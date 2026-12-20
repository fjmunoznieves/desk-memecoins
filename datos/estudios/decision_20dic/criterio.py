import csv, math, statistics as st, sys, datetime as dt
from statistics import NormalDist
csv.field_size_limit(10**9)
D=sys.argv[1]
W=list(csv.DictReader(open(D+"/datos/frente_w.tsv"),delimiter="\t"))
WR=list(csv.DictReader(open(D+"/datos/frente_wr.tsv"),delimiter="\t"))
NI=int(open(D+"/datos/contador_intentos.txt").read().split()[0])
W3V=1796807700  # 9-dic 09:15
W4=1796811300
def T(r): return int(float(r["ts"]))
def rows(L,cond,k,mk,tp):
    out=[]
    for r in L:
        if not cond(r): continue
        if r["estado"]=="medido" and r.get(k) not in ("",None):
            out.append((T(r),float(r[k]),tp(r),r["sym"],r["token"],r["cadena"],False))
        elif r["estado"].startswith("sin datos"):
            out.append((T(r),-20.0,False,r["sym"],r["token"],r["cadena"],True))
    return sorted(out)
def dsr(u,n_int):
    n=len(u); sd=st.stdev(u); sr=st.mean(u)/sd if sd else 0
    g=0.5772; Z=NormalDist().inv_cdf
    sr0=math.sqrt(1/n)*((1-g)*Z(1-1/n_int)+g*Z(1-1/(n_int*math.e)))
    m=st.mean(u); s=st.pstdev(u) or 1
    g3=sum(((x-m)/s)**3 for x in u)/n; g4=sum(((x-m)/s)**4 for x in u)/n
    den=1-g3*sr+(g4-1)/4*sr**2
    return NormalDist().cdf((sr-sr0)*math.sqrt(n-1)/math.sqrt(den)) if den>0 else 0
f=lambda x:f"{x:+.1f}".replace(".",",").replace("-","−")
def fila(nom,L):
    n=len(L); u=[x[1] for x in L]; rug=sum(x[6] for x in L); tp=sum(x[2] for x in L)
    s=sorted(u,reverse=True); h=n//2
    ac=tp/n*100; s3=sum(s[3:]); cumple=n>=30 and ac>=33 and s3>0
    # 7 pruebas sobre USD (u ya incluye 6 %); costo doble: restar 6 % extra del monto de salida aprox: u12 = u - 0.06*(u+20)/0.94
    u12=[x-0.06*(x+20)/0.94 if x>-20 else x for x in u]
    sd=st.stdev(u); t=st.mean(u)/(sd/math.sqrt(n)) if sd else 0
    oos=sum(u[int(n*.7):]); v=[sum(u[i*n//6:(i+1)*n//6]) for i in range(6)]; vp=sum(x>0 for x in v)
    d=dsr(u,NI); ok=[n>=100,sum(u12)>0,oos>0,vp>=5,t>3,d>=.95]
    l50=sum(u[-50:])
    print(f"| {nom} | {n} ({rug} rugs) | {ac:.0f} % | {f(sum(x for x in u if x>0))} / {f(sum(x for x in u if x<0))} | {f(sum(u))} | {f(s3)} | {f(sum(u[:h]))} / {f(sum(u[h:]))} | {'SÍ' if cumple else 'NO'} | {sum(ok)+1}/7 (t {t:.2f}, DSR {d:.2f}, vent {vp}/6, 30% {f(oos)}) | últ.50 {f(l50)} |")
    return L
print("| regla | n con rugs | acierto | gan / pérd | neto | sin top3 | mitades | criterio | 7 pruebas | retiro |")
print("|---|---|---|---|---|---|---|---|---|---|")
tpW=lambda r:r["motivo"]=="TP x2"
fila("W BSC",rows(W,lambda r:r["cadena"]=="bsc","usd20",0,tpW))
fila("W RH",rows(W,lambda r:r["cadena"]=="robinhood","usd20",0,tpW))
fila("W Solana",rows(W,lambda r:r["cadena"]=="solana","usd20",0,tpW))
fila("W total",rows(W,lambda r:True,"usd20",0,tpW))
tpB=lambda r:(r.get("motivo_b") or "").startswith(("TP","mitad"))
fila("W-3 BSC todo",rows(W,lambda r:r["cadena"]=="bsc","usd20_b",0,tpB))
fila("W-3 BSC en vivo",rows(W,lambda r:r["cadena"]=="bsc" and T(r)>=W3V,"usd20_b",0,tpB))
tpC=lambda r:(r.get("motivo_c") or "").startswith("TP")
fila("W-4 RH",rows(W,lambda r:r["cadena"]=="robinhood" and T(r)>=W4,"usd20_c",0,tpC))
tpR=lambda r:r["motivo"].startswith(("TP","mitad"))
LB=fila("W-R BSC",rows(WR,lambda r:r["cadena"]=="bsc","usd20",0,tpR))
LR=fila("W-R RH",rows(WR,lambda r:r["cadena"]=="robinhood","usd20",0,tpR))
fila("W-R total",rows(WR,lambda r:True,"usd20",0,tpR))
print("pendientes W-R:",sum(r["estado"]=="pendiente" for r in WR),"W:",sum(r["estado"]=="pendiente" for r in W))
for nom,L in (("W-R BSC",LB),("W-R RH",LR)):
    print(nom,"top3:",[(x[3],x[4],round(x[1],1)) for x in sorted(L,key=lambda x:-x[1])[:3]])
