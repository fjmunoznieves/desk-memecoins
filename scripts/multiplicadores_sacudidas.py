import runpy,io,contextlib,statistics as st
buf=io.StringIO()
with contextlib.redirect_stdout(buf): g=runpy.run_path("scripts/multiplicadores_captura.py")
S=[e for e in g["TT"] if e["cob"]>=20 or not e["viva"]]
W=[]
for e in S:
    v=[c for c in e["v"] if c[0]>=e["t0"]]
    if len(v)<3 or not v[1][4]: continue
    p=v[1][4]; cl=[c[4]/p for c in v[1:]]
    j15=next((j for j,x in enumerate(cl) if x>=1.5),None)
    if j15 is None: continue
    jt=max(range(len(cl)),key=lambda j:cl[j])
    dd=min(cl[:j15+1]); W.append((e,dd,j15,jt,cl[jt],min(cl[jt:])))
print("multiplicaron x1.5:",len(W))
for t in (0.9,0.8,0.7,0.5):
    print(f" cayeron bajo {t}x antes de tocar x1.5: {sum(dd<t for _,dd,*r in W)/len(W)*100:.0f} %")
print(" minutos hasta x1.5 mediana",st.median(j for _,_,j,*r in W)," hasta techo mediana",st.median(jt for *_,jt,_,_ in [(a,b,c,d,e,f) for a,b,c,d,e,f in W]))
print(" techo mediano",st.median(x[4] for x in W)," minimo tras techo mediano",st.median(x[5] for x in W))
print(" toca x1.5 en <=1 min:",sum(j<=1 for _,_,j,*r in W)/len(W)*100)
u=g["usd"]
print("si vendiera EXACTO en el techo los 403:",round(sum(u(x[4]) for x in W)), " a la mitad del recorrido:",round(sum(u(1+(x[4]-1)/2) for x in W)))
L=[e for e in S if e not in [x[0] for x in W]]
print("los demás",len(S)-len(W))
