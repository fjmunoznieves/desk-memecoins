"""Integral 3-dic (11): combinaciones de los rangos de acción que se sostienen en las dos mitades (perfil_an.py), captura realista y con tope 100/20. Paper."""
import runpy,io,contextlib
buf=io.StringIO()
with contextlib.redirect_stdout(buf): g=runpy.run_path("scripts/perfil_an.py")
T=g["T"];corte=g["corte"];usd=lambda m:20*m*0.94-20
def tpsl(e,tp,sl):
    v=e["v"]
    for i,c in enumerate(v):
        x=c[4]/e["p0"]
        if x>=tp or x<=sl:
            nx=v[i+1][1] if i+1<len(v) else c[4]; return min(c[4],nx)/e["p0"]
    return v[-1][4]/e["p0"]
def trail(e):
    mx=e["p0"]
    for c in e["v"]:
        o,h,l,cl=c[1:5];niv=mx*0.7
        if l<=niv: return min(o,cl,niv)/e["p0"]
        mx=max(mx,h)
    return e["v"][-1][4]/e["p0"]
def cap(L,fm):
    ops=sorted(L,key=lambda e:e["t0"]);caja=100;ab=[];res=[]
    for e in ops:
        m=fm(e);t1=e["t0"]+3600*24
        for a in [a for a in ab if a[0]<=e["t0"]]: caja+=20+a[1];ab.remove(a)
        if len(ab)>=5 or caja<20: continue
        u=usd(m);caja-=20;ab.append((t1,u));res.append(u)
    return sum(res),len(res)
C={"MC>=175k":lambda e:e["mc"]>=175000,"liq/MC<21":lambda e:e["liq_mc"] is not None and e["liq_mc"]<20.7,"c1>=107":lambda e:e["c1"] is not None and e["c1"]>=107,
   "c5<0":lambda e:e["c5"] is not None and e["c5"]<-0.14,"bs5<1.4":lambda e:e["bs5"] is not None and e["bs5"]<1.4}
import itertools
for r in (1,2,3,4,5):
  for combo in itertools.combinations(C,r):
    L=[e for e in T if all(C[k](e) for k in combo)]
    if len(L)<20: continue
    M1=[e for e in L if e["ts"]<corte];M2=[e for e in L if e["ts"]>=corte]
    w=lambda S:sum(e["res"]=="G" for e in S)/len(S)*100 if S else 0
    out=[]
    for nm,fm in (("trail30real",trail),("tp2/sl50",lambda e:tpsl(e,2,0.5)),("tp1.5/sl30",lambda e:tpsl(e,1.5,0.7))):
        a=sorted([usd(fm(e)) for e in L],reverse=True)
        s1=sum(usd(fm(e)) for e in M1);s2=sum(usd(fm(e)) for e in M2);ct,cn=cap(L,fm)
        out.append(f"{nm} {sum(a):+.0f}/st3 {sum(a[3:]):+.0f} m1 {s1:+.0f} m2 {s2:+.0f} tope {ct:+.0f}({cn})")
    print(f"{' & '.join(combo):40s} n{len(L):4d} G m1 {w(M1):.0f}% m2 {w(M2):.0f}% | "+" | ".join(out))
