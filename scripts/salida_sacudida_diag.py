import runpy,io,contextlib,statistics as st
buf=io.StringIO()
with contextlib.redirect_stdout(buf): g=runpy.run_path("scripts/salida_sacudida.py")
S,sim,marcas=g["S"],g["sim"],g["marcas"]
W=[]
for e in S:
    if marcas(e)<1: continue
    y=sim(e,"A")
    if not y or y[0]<1.5: continue
    v=[c for c in e["v"] if c[0]>=e["t0"]]; p=v[1][4]
    pre_max=None
    W.append(y)
print("multiplicadores con 1+ señal:",len(W))
for lo,hi in ((0,0.7),(0.7,1),(1,1.5),(1.5,2),(2,99)):
    Z=[y for y in W if lo<=y[1]<hi]; print(f" vendió entre {lo}x y {hi}x: {len(Z)} ({len(Z)/len(W)*100:.0f} %) techo mediano {st.median([y[0] for y in Z]) if Z else 0:.2f}")
