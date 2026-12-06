# Las 3 reglas de rango congeladas (6-dic) sobre el universo C (tokens de creadores/A, 180 días jun-dic). C está SESGADO (A elegidas por ganar): solo descriptivo; se compara con BASE sin filtro.
import io,contextlib,datetime,os
os.environ["SALIDA"]="/dev/null"
src=open("scripts/solana_rango.py").read()
src=src[src.index("import os"):src.index("CAND = []")].replace('s["u"] in "VM"','s["u"] in "C"').replace('p2(f"SOLANA','pass #').replace('p2("Velocidad','pass #')
buf=io.StringIO()
with contextlib.redirect_stdout(buf): exec(src)
f=lambda z:datetime.datetime.fromtimestamp(z,datetime.UTC).strftime("%Y-%m-%d")
t=[x["s"]["ts"][x["k"]] for x in S]
print("C tokens",len(T),"cruces",len(S),f(min(t)),"→",f(max(t)))
import collections
mes=collections.Counter(f(z)[:7] for z in t); print(sorted(mes.items()))
rng=random.Random(7)
for nom,L,v,rt,en in [("R1",0.1,80,None,"TP x2 / piso -50 %"),("R2",0.15,40,None,"trailing 20 % desde x1.5 / piso -35 %"),("R3",0.5,20,.3,"TP x3 / piso -50 %")]:
    I=[i for i,x in enumerate(S) if x["L"]==L and x["vel"]<=v and (rt is None or x["retro"]<=rt)]
    R=[res(i,en) for i in I]; ok=0
    for _ in range(1000):
        idx=list(range(len(I))); rng.shuffle(idx); h=len(idx)//2
        ok+=sum(20*R[j][0] for j in idx[:h])>0 and sum(20*R[j][0] for j in idx[h:])>0
    # por mes
    pm=collections.defaultdict(float)
    for i,r in zip(I,R): pm[f(S[i]["s"]["ts"][S[i]["k"]])[:7]]+=20*r[0]
    print(nom,"n",len(I),f"acierto {100*sum(r[0]>0 for r in R)/max(1,len(R)):.0f} %",f"{sum(20*r[0] for r in R):+.0f}","sin top3",f"{s3(I,R)[0]:+.0f}","mitades",ok/10,"%","cartera",f"{cartera(R):+.0f}","| por mes",{k:round(v_) for k,v_ in sorted(pm.items())})
    # base nivel
    J=[i for i,x in enumerate(S) if x["L"]==L]; RB=[res(i,en) for i in J]
    print("   BASE sin filtro mismo nivel y salida: n",len(J),f"{sum(20*r[0] for r in RB):+.0f}")
