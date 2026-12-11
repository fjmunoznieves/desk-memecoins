import gzip,json,glob,bisect,time,collections,statistics as st
S='/tmp/claude-0/-home-user/9c5abfb8-2fa7-59c9-af62-7af34d35aefe/scratchpad/'
T={}
def add(tok,sym,velas_list):
  v={}
  for vv in velas_list:
    for c in vv: v[c[0]]=c
  v=[v[k] for k in sorted(v)]
  if len(v)<30: return
  cl=[c[4]*1e9 for c in v]
  if max(cl)>5e8: return   # xStocks / precios absurdos
  # quitar picos sueltos hacia arriba (cierre >3x mediana 10 previas y la siguiente vuelve)
  for i in range(10,len(v)):
    m=st.median(cl[i-10:i])
    if cl[i]>3*m and ((min(cl[i+1:i+4]) if i+1<len(v) else 0)<1.5*m or i>=len(v)-4): cl[i]=m
  T[tok]=dict(sym=sym,t=[c[0] for c in v],c=cl,h=[min(c[2]*1e9,cl[i]*1.5) for i,c in enumerate(v)],l=[c[3]*1e9 for c in v],vol=[c[5] for c in v])
for f in glob.glob(S+'sh/*.gz'):
  try:
    for line in gzip.open(f,'rt'):
      d=json.loads(line)
      if d['tok'] in T: continue
      add(d['tok'],d.get('sym',''),[p.get('v') or [] for p in d['pools']])
  except Exception as e: pass
n_sh=len(T)
print('tokens con velas',len(T),'(solana_hist',n_sh,')')
import pickle; pickle.dump(T,open(S+'niv/T.pkl','wb'))
LV=[1e5,2e5,3e5,5e5,1e6,2e6,5e6,1e7]
def usd(o): return 20*(o*0.94-1)
R=collections.defaultdict(list)
for tok,x in T.items():
  t,c,h,l,v=x['t'],x['c'],x['h'],x['l'],x['vol']
  for L in LV:
    # anclaje: primera vela con cierre >=0.7L, sin haber estado >=L antes
    i=next((k for k in range(len(c)) if c[k]>=0.7*L),None)
    if i is None or i<5: continue
    if max(c[:i+1])>=L: continue
    t0=t[i]
    j20=bisect.bisect_left(t,t0-1200); j5=bisect.bisect_left(t,t0-300)
    if t0-t[j20]>1500: continue
    w20=range(j20,i+1); w5=range(j5,i+1)
    r20=c[i]/c[j20]; r5=c[i]/c[j5]
    vol20=sum(v[k] for k in w20); vol5=sum(v[k] for k in w5)
    mx=max(h[k] for k in w20); dd=min(l[k] for k in w20)/mx-1
    edad=(t0-t[0])/3600; maxprev=max(c[:j20+1])/L if j20>0 else 0
    # resultado: cruza L (2 cierres seguidos) en 24 h?
    fin=bisect.bisect_left(t,t0+86400)
    cruza=None
    for k in range(i+1,min(fin,len(c)-1)):
      if c[k]>=L and c[k+1]>=L: cruza=t[k]; break
    # plata: entra vela siguiente, TP en L (2 cierres) o piso -35 por cierre, o cierre 24h
    if i+1>=len(c) or t[i+1]-t0>300: continue
    pe=c[i+1]; o=None
    for k in range(i+2,min(fin,len(c))):
      if c[k]>=L: o=min(L/pe,5.0); break
      if c[k]<0.65*pe: o=c[k]/pe; break
    if o is None: o=min(c[min(fin,len(c))-1]/pe,5.0)
    R[L].append(dict(tok=tok,sym=x['sym'],dia=time.strftime('%m-%d',time.gmtime(t0)),y=cruza is not None,min_cruce=(cruza-t0)/60 if cruza else None,
      r20=r20,r5=r5,vol20=vol20/L,vol5=vol5/L,dd=dd,edad=edad,maxprev=maxprev,z=usd(o)))
pickle.dump(dict(R),open(S+'niv/R.pkl','wb'))
for L in LV:
  A=R[L]
  if len(A)<20: print(f'\n== {L/1e3:.0f}k: n{len(A)} (pocos)'); continue
  y=[a for a in A if a['y']]; nn=[a for a in A if not a['y']]
  zs=sorted([a['z'] for a in A],reverse=True)
  print(f"\n== {L/1e3:.0f}k: se acercan (>=70%) {len(A)} | cruzan {len(y)} ({100*len(y)/len(A):.0f}%) | min hasta cruzar mediana {st.median([a['min_cruce'] for a in y]) if y else 0:.0f} | BASE entrar al 70%: USD {sum(zs):+.0f} s3 {sum(zs[3:]):+.0f}")
  for k in ('r20','r5','vol20','vol5','dd','edad','maxprev'):
    xs=sorted(A,key=lambda a:a[k]); n=len(xs); q=[xs[i*n//4:(i+1)*n//4] for i in range(4)]
    print(f"  {k:7} cruzan {st.median([a[k] for a in y]):.3g} vs no {st.median([a[k] for a in nn]):.3g} | cuartiles: "+' | '.join(f"{g[0][k]:.3g}-{g[-1][k]:.3g}: {100*sum(a['y'] for a in g)/len(g):.0f}% {sum(a['z'] for a in g):+.0f}" for g in q))
