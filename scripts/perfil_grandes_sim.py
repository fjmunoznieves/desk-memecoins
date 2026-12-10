"""Simulación papel del perfil de los grandes con velas GT 1 min. 20 USD por señal, costos 6 %, tope 100 USD (máx 5 abiertas)."""
import json,gzip,glob,sys,collections
D=sys.argv[1] if len(sys.argv)>1 else 'datos/estudios/perfil_grandes'
X=[]
for fn in glob.glob(D+'/velas_*.jsonl.gz'):
  for l in gzip.open(fn,'rt'):
    try: X.append(json.loads(l))
    except ValueError: pass
def limpiar(v):  # solo quita picos HACIA ARRIBA aislados (regla 6-dic)
  out=[]
  for i,c in enumerate(v):
    a=v[i-1][4] if i else c[4]; b=v[i+1][4] if i+1<len(v) else c[4]
    if c[4]>3*max(a,b) and i: continue
    out.append(c)
  return out
SAL=[('TP x2 / piso -35',2,0.65,None),('TP x3 / piso -50',3,0.5,None),('TP x5 / piso -50',5,0.5,None),('TP x10 / piso -50',10,0.5,None)]
def sim(x,tp,pi):
  ts=x['ts']; v=limpiar([c for c in x['v'] if c[0]>=ts])
  if not v or v[0][0]-ts>300: return None
  p=v[0][4]
  for j in range(1,len(v)):
    c=v[j][4]
    if c>=tp*p: nx=v[j+1][1] if j+1<len(v) else c; return dict(m=min(c,nx,tp*p)/p,t=v[j][0],y=1)
    if c<pi*p: return dict(m=c/p,t=v[j][0],y=0)
  return dict(m=v[-1][4]/p,t=v[-1][0],y=0)
print(f"velas bajadas: {len(X)} tokens de 1.744 | {collections.Counter(x['cad'] for x in X)}")
for cad in ('solana','bsc','robinhood'):
  C=sorted([x for x in X if x['cad']==cad],key=lambda x:x['ts'])
  if not C: continue
  sin=[x for x in C if sim(x,2,0.65) is None]
  print(f"\n===== {cad}: con perfil {len(C)} | sin velas en los 5 min tras verlo {len(sin)} (peor caso -20 c/u = {-20*len(sin)})")
  for nom,tp,pi,_ in SAL:
    R=[]; abiertas=[]
    for x in C:
      r=sim(x,tp,pi)
      if r is None: continue
      abiertas=[t for t in abiertas if t>x['ts']]
      if len(abiertas)>=5: continue
      abiertas.append(r['t']); R.append((x,20*(r['m']*0.94-1),r))
    if not R: continue
    u=sorted([z for _,z,_ in R],reverse=True); g=sum(z for z in u if z>0); p=sum(z for z in u if z<0); h=len(R)//2
    m1=sum(z for _,z,_ in R[:h]); m2=sum(z for _,z,_ in R[h:])
    print(f"  {nom:18} medidas {len(R):4} | acierto {100*sum(r['y'] for _,_,r in R)/len(R):3.0f} % | gan +{g:7.1f} pér {p:8.1f} | neto {g+p:+8.1f} | sin top3 {sum(u[3:]):+8.1f} | mitades {m1:+7.1f} / {m2:+7.1f} | neto con 'sin velas' como -20: {g+p-20*len(sin):+8.1f}")
  top=sorted([(sim(x,10,0.5),x) for x in C if sim(x,10,0.5)],key=lambda t:-t[0]['m'])[:5]
  print('  mejores (TP x10):',', '.join(f"{x['sym'][:10]} x{r['m']:.1f}" for r,x in top))
