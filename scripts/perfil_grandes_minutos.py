exec(open('scripts/perfil_grandes_sim.py').read().split("print(f\"velas bajadas")[0])
def run(x,K,tp,pi,need):
  ts=x['ts']; v=limpiar([c for c in x['v'] if c[0]>=ts])
  if not v or v[0][0]-ts>300: return None
  w=[c for c in v if c[0]<=ts+K*60] or v[:1]; post=[c for c in v if c[0]>w[-1][0]]
  if need and len(w)<K+1: return 'no'
  if not post: return None
  p=w[-1][4]
  for j,c in enumerate(post):
    if c[4]>=tp*p:
      if c[5]<20*tp: return dict(m=1.0,y=0,t=c[0])
      return dict(m=tp,y=1,t=c[0])
    if c[4]<pi*p: return dict(m=c[4]/p,y=0,t=c[0])
  return dict(m=post[-1][4]/p,y=0,t=post[-1][0])
for cad in ('solana','bsc','robinhood'):
  C=sorted([x for x in X if x['cad']==cad and x['mc']>=10000],key=lambda x:x['ts'])
  for K in (0,5,10):
   for need in (False,True):
    for tp,pi in ((2,0.65),(3,0.5),(5,0.5)):
      R=[];ab=[]
      for x in C:
        r=run(x,K,tp,pi,need)
        if not isinstance(r,dict): continue
        ab=[t for t in ab if t>x['ts']]
        if len(ab)>=5: continue
        ab.append(r['t']); R.append(20*(r['m']*0.94-1))
      if not R: continue
      u=sorted(R,reverse=True); h=len(R)//2
      print(f"{cad:9} min {K:2} {'vela cada minuto' if need else 'BASE sin filtro  '} TP x{tp}/piso {int((pi-1)*100)}: n {len(R):3} acierto {100*sum(z>0 for z in R)/len(R):3.0f} % neto {sum(R):+8.1f} sin top3 {sum(u[3:]):+8.1f} mitades {sum(R[:h]):+7.1f} / {sum(R[h:]):+7.1f}")
