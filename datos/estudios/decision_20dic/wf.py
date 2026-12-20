import csv, sys, time, datetime as dt, numpy as np, collections
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
csv.field_size_limit(10**9)
D=sys.argv[1]; MODO=sys.argv[2] if len(sys.argv)>2 else "pesimista"
R=list(csv.DictReader(open(D+"/datos/frente_w_registro.tsv"),delimiter="\t"))
now=time.time()
K=['mc','liq_mc','c1','c5','v5mc','bs5','sol','bsc','edad','temp','hip','hip_reciente','ret_k','max_k','dd_k','volmc_k','verdes_k']
def nv(x):
    try: return float(x)
    except: return np.nan
rows=[]
for r in R:
    ts=int(r["ts"])
    if ts>now-25*3600: continue
    if r["cadena"] not in ("bsc","robinhood","solana"): continue
    if r["y_w"]!="":
        u=20*float(r["mult"])*0.94-20; y=int(r["y_w"])
    else:
        if MODO=="optimista": continue
        u=-20.0; y=0
    x=[nv(r[k]) for k in K]
    x[K.index('mc')]=np.log10(x[K.index('mc')]) if x[K.index('mc')]>0 else np.nan
    rows.append(dict(ts=ts,dia=r["hora_utc"][:10],cad=r["cadena"],x=x,y=y,u=u,sen=r["senal"]=="1",sym=r["sym"]))
dias=sorted(set(r["dia"] for r in rows))
def mod(): return make_pipeline(SimpleImputer(strategy="median",add_indicator=True),StandardScaler(),LogisticRegression(C=0.5,max_iter=2000))
f=lambda v:f"{v:+.1f}"
def s3(u): return sum(sorted(u,reverse=True)[3:])
TR=int(sys.argv[3]) if len(sys.argv)>3 else 5; TE=2
res=collections.defaultdict(list)
print("modo",MODO,"dias",dias[0],dias[-1],len(dias),"filas",len(rows),"train",TR,"test",TE)
i=TR
while i<len(dias):
    trd=set(dias[i-TR:i]); ted=set(dias[i:i+TE])
    tr=[r for r in rows if r["dia"] in trd]; te=[r for r in rows if r["dia"] in ted]
    X=np.array([r["x"] for r in tr]); y=np.array([r["y"] for r in tr])
    if y.sum()<5: i+=TE; continue
    m=mod().fit(X,y); ptr=m.predict_proba(X)[:,1]; thr=np.quantile(ptr,0.9)
    p=m.predict_proba(np.array([r["x"] for r in te]))[:,1]
    lin=f"test {min(ted)}..{max(ted)}"
    for cad in ("bsc","robinhood","solana"):
        nuevo=[r["u"] for r,pp in zip(te,p) if r["cad"]==cad and pp>=thr]
        cong=[r["u"] for r in te if r["cad"]==cad and r["sen"]]
        res[(cad,"nuevo")].append(nuevo); res[(cad,"cong")].append(cong)
        lin+=f" | {cad[:3]} nuevo n{len(nuevo)} {f(sum(nuevo))} vs W n{len(cong)} {f(sum(cong))}"
    print(lin); i+=TE
print()
for cad in ("bsc","robinhood","solana"):
    a=res[(cad,"nuevo")]; b=res[(cad,"cong")]
    A=[x for w in a for x in w]; B=[x for w in b for x in w]
    gana=sum(1 for x,y in zip(a,b) if sum(x)>sum(y))
    print(f"{cad}: NUEVO n{len(A)} neto {f(sum(A))} sin top3 {f(s3(A))} acierto {np.mean([x>0 for x in A])*100 if A else 0:.0f}% | W CONGELADO n{len(B)} neto {f(sum(B))} sin top3 {f(s3(B))} | ventanas donde gana el nuevo {gana}/{len(a)}")
