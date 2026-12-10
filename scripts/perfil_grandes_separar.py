"""Fran 10-dic 10:28: de los 1.744 con perfil, qué separa a los que multiplicaron de los que no, vigilando minuto a minuto.
Para cada minuto k desde que se vio: rasgos observables HASTA k; resultado = desde el precio en k, x3 antes de -50 % (24 h)."""
import json,gzip,glob,statistics as st,collections,math,sys
X=[]
for fn in glob.glob('datos/estudios/perfil_grandes/velas_*.jsonl.gz'):
  for l in gzip.open(fn,'rt'):
    try: X.append(json.loads(l))
    except ValueError: pass
def limpiar(v):
  out=[]
  for i,c in enumerate(v):
    a=v[i-1][4] if i else c[4]; b=v[i+1][4] if i+1<len(v) else c[4]
    if i and c[4]>3*max(a,b): continue
    out.append(c)
  return out
# ganador global (para contar, como Fran): máx cierre sostenido (2.º mayor) en 24 h >= x3 sobre el precio al verlo
G=0;T=0
for x in X:
  v=limpiar([c for c in x['v'] if c[0]>=x['ts']])
  if not v or v[0][0]-x['ts']>300: continue
  T+=1; cs=sorted(c[4] for c in v[1:]); 
  if len(cs)>=2 and cs[-2]>=3*v[0][4]: G+=1
print(f'tokens con velas al verlos {T} | hicieron x3 sostenido en 24 h desde el precio al verlos: {G}')
def rasgos(x,k):
  ts=x['ts']; v=limpiar([c for c in x['v'] if c[0]>=ts-600])
  pre=[c for c in v if c[0]<ts]; w=[c for c in v if ts<=c[0]<=ts+k*60]; post=[c for c in v if c[0]>ts+k*60 and c[0]<=ts+86400]
  if not w or w[0][0]-ts>300 or len(post)<2: return None
  p0=w[0][4]; pk=w[-1][4]; mx=max(c[2] for c in w); mn=min(c[3] for c in w)
  vol=sum(c[5] for c in w); n=len(w)
  ult=[c for c in w if c[0]>ts+k*60-300]; ant=[c for c in w if c[0]<=ts+k*60-300]
  r=dict(ret=pk/p0, dd=pk/mx, fondo=mn/p0, velas_min=n/(k+1), verdes=sum(c[4]>=c[1] for c in w)/n,
         vol_usd=vol, vol_ult5=sum(c[5] for c in ult), acel=(sum(c[5] for c in ult)+1)/(sum(c[5] for c in ant)/max(len(ant),1)*5+1) if k>=10 else None,
         mc=x['mc'], mc_k=x['mc']*pk/p0, pre_vol=sum(c[5] for c in pre), pre_ret=(p0/pre[0][1] if pre else None),
         mecha=max((c[2]/max(c[4],1e-30) for c in w),default=1))
  y=None
  for c in post:
    if c[4]>=3*pk: y=1;break
    if c[4]<0.5*pk: y=0;break
  if y is None: y=0
  return r,y
for cad in ('solana','bsc','robinhood'):
  C=sorted([x for x in X if x['cad']==cad and x['mc']>=10000],key=lambda x:x['ts'])
  h=len(C)//2; corte=C[h]['ts']
  for k in (0,5,15,30,60):
    F=[(x,)+rr for x in C for rr in [rasgos(x,k)] if rr]
    if not F: continue
    A=[f for f in F if f[0]['ts']<corte]; B=[f for f in F if f[0]['ts']>=corte]
    yb=sum(f[2] for f in F)/len(F)
    print(f'\n== {cad} vigilando hasta el minuto {k}: vivos {len(F)} | x3 desde ahí {sum(f[2] for f in F)} ({100*yb:.0f} %)')
    for v in F[0][1]:
      xs=[(f[1][v],f[2],f[0]['ts']<corte) for f in F if f[1][v] is not None]
      if len(xs)<60: continue
      xs.sort(key=lambda t:t[0]); k3=len(xs)//3
      def tasa(S): return 100*sum(y for _,y,_ in S)/max(len(S),1)
      tr=[xs[:k3],xs[k3:2*k3],xs[2*k3:]]
      # estabilidad: mismo orden en las dos mitades
      ta=[tasa([s for s in t if s[2]]) for t in tr]; tb=[tasa([s for s in t if not s[2]]) for t in tr]
      flag=''
      if max(ta)-min(ta)>=8 and max(tb)-min(tb)>=8 and ta.index(max(ta))==tb.index(max(tb)): flag=' <== se repite en las 2 mitades'
      print(f'   {v:9} tercil bajo/medio/alto %x3: {tasa(tr[0]):4.0f} /{tasa(tr[1]):4.0f} /{tasa(tr[2]):4.0f}  (mitad1 {ta[0]:.0f}/{ta[1]:.0f}/{ta[2]:.0f} mitad2 {tb[0]:.0f}/{tb[1]:.0f}/{tb[2]:.0f}) cortes {xs[k3][0]:.3g}|{xs[2*k3][0]:.3g}{flag}')
print('\n######## SIMULACIÓN: entrar en el minuto k SOLO si el rasgo supera el corte aprendido en la 1.ª mitad (tercil alto) ########')
def entra(x,k,tp,pi):
  ts=x['ts']; v=limpiar([c for c in x['v'] if c[0]>=ts])
  w=[c for c in v if c[0]<=ts+k*60]; post=[c for c in v if c[0]>ts+k*60 and c[0]<=ts+86400]
  pk=w[-1][4]
  for c in post:
    if c[4]>=tp*pk: return (tp if c[5]>=20*tp else 1.0), c[0]
    if c[4]<pi*pk: return min(c[4]/pk,pi), c[0]
  return (min(post[-1][4]/pk,tp) if post else 1.0), (post[-1][0] if post else ts)
REG=[('bsc',5,'vol_usd'),('bsc',15,'vol_usd'),('bsc',30,'vol_ult5'),('solana',15,'vol_usd'),('solana',30,'vol_usd'),('robinhood',5,'velas_min'),('robinhood',15,'velas_min')]
for cad,k,var in REG:
  C=sorted([x for x in X if x['cad']==cad and x['mc']>=10000],key=lambda x:x['ts']); corte=C[len(C)//2]['ts']
  F=[(x,)+rr for x in C for rr in [rasgos(x,k)] if rr]
  A=sorted(f[1][var] for f in F if f[0]['ts']<corte and f[1][var] is not None); cut=A[2*len(A)//3]
  for tp,pi in ((2,0.65),(3,0.5),(5,0.5)):
    for nom,S in (('1.ª mitad (aprende)',[f for f in F if f[0]['ts']<corte]),('2.ª mitad (PRUEBA)',[f for f in F if f[0]['ts']>=corte])):
      R=[];ab=[]
      for f in S:
        if f[1][var] is None or f[1][var]<cut: continue
        if cad=='robinhood' and var=='velas_min' and f[1][var]<=cut: continue
        ab=[t for t in ab if t>f[0]['ts']]
        if len(ab)>=5: continue
        m,tf=entra(f[0],k,tp,pi); ab.append(tf); R.append(20*(m*0.94-1))
      if not R: continue
      u=sorted(R,reverse=True)
      print(f"{cad:9} min {k:2} {var}≥{cut:.3g} TP x{tp}/piso {int((pi-1)*100)} {nom:20}: n {len(R):3} acierto {100*sum(z>0 for z in R)/len(R):3.0f} % neto {sum(R):+7.1f} sin top3 {sum(u[3:]):+7.1f}")
