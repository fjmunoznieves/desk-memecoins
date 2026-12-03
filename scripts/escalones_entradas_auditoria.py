import runpy,io,contextlib,sys
sys.argv=['x']
buf=io.StringIO()
with contextlib.redirect_stdout(buf): g=runpy.run_path("scripts/escalones_entradas.py")
A,INFO,THR,ZON,salida,usd,perfil,corte=g["A"],g["INFO"],g["THR"],g["ZON"],g["salida"],g["usd"],g["perfil"],g["corte"]
for lo,hi in ((20000,100000),(100000,300000),(20000,1000000)):
  E={}
  for a in sorted(A,key=lambda a:(a["tok"],a["t"])):
    if a["tok"] in E or not lo<=a["L"]<hi: continue
    e=INFO.get(a["tok"])
    if not e or not perfil(e,"c1>=107"): continue
    if a["mecha"]>=THR[ZON(a["L"])]: continue
    E[a["tok"]]=a
  R=[]
  for a in E.values():
    s=salida(a,3)
    if s: R.append((usd(s[2]),a,s))
  R.sort(key=lambda x:-x[0]); u=[x[0] for x in R]
  print(f"{lo/1e3:.0f}-{hi/1e3:.0f}k n {len(R)} total {sum(u):+.0f} sin top3 {sum(u[3:]):+.0f} sin top10 {sum(u[10:]):+.0f} mediana {sorted(u)[len(u)//2]:+.1f}")
  for x in R[:5]: print("   ",x[1]["tok"],INFO[x[1]["tok"]].get("sym"),x[1]["cad"],f"L {x[1]['L']}",f"x{x[2][2]:.1f}",f"{(x[2][1]-x[2][0])/60:.0f} min")
