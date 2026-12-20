import csv,sys,statistics as st,datetime as dt
D=sys.argv[1]
R=list(csv.DictReader(open(D+"/datos/salidas_sombra.tsv"),delimiter="\t"))
def num(x):
    try: return float(x)
    except: return None
def hts(s):
    try: return int(dt.datetime.strptime(s[:16],"%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp())
    except: return None
f=lambda x:f"{x:+.1f}"
for h,cols in (("H25",("copiaA_pct","liq20_pct")),("H33",("esc35_pct","trail30_pct"))):
    L=[r for r in R if r["hip"]==h]
    for col in cols:
        S=[]
        seen=set()
        for r in sorted(L,key=lambda r:int(r["ts"])):
            p=num(r[col])
            if p is None: continue
            t0=int(r["ts"]); t1=hts(r.get("copiaA_hora","")) if col=="copiaA_pct" else None
            S.append((t0,t1 or t0+7*86400,p,r["token"],r["sym"]))
        if not S: print(h,col,"sin medidas"); continue
        u=[12*(1+p/100)*0.94-12 for *_,p,_,_ in [(a,b,c,d,e) for a,b,c,d,e in S]]
        u=[12*(1+x[2]/100)*0.94-12 for x in S]
        n=len(u); s5=sum(sorted(u,reverse=True)[5:])
        # tope de caja
        def caja(reinv):
            c=100.0; ab=[]; tom=sal=0; tok=set()
            for t0,t1,p,tk,sy in S:
                for a in [a for a in ab if a[0]<=t0]: c+=a[1]; ab.remove(a); tok.discard(a[2])
                size=min(20, c) if not reinv else max(20, (c+sum(a[3] for a in ab))/5)
                if len(ab)>=5 or tk in tok or c<20: sal+=1; continue
                size=min(size,c); c-=size; tom+=1; tok.add(tk)
                ab.append((t1,size*(1+p/100)*0.94,tk,size))
            for a in ab: c+=a[1]
            return tom,sal,c
        t1_,s1_,c1=caja(False); t2_,s2_,c2=caja(True)
        print(f"{h} {col}: n {n} | total {f(sum(u))} (12 USD c/u) | sin top5 {f(s5)} | mediana {st.median(u):+.2f} | tope 100/20/5: tomadas {t1_} saltadas {s1_} caja final {c1:.1f} ({f(c1-100)}) | reinvirtiendo: caja {c2:.1f} ({f(c2-100)})")
