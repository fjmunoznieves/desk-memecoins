import pickle,collections,calendar,statistics as st
S='/tmp/claude-0/-home-user/9c5abfb8-2fa7-59c9-af62-7af34d35aefe/scratchpad/billeteras/'
D=pickle.load(open(S+'trades_limpios.pkl','rb')); tr,crea,nac=D['tr'],D['crea'],D['nac']
CORTE=calendar.timegm((2026,12,8,0,0,0))
def rasgos(m,k):
  L=tr[m]; t0=nac[m]; w=[x for x in L if x[0]<=t0+k*60]; post=[x for x in L if x[0]>t0+k*60]
  if len(w)<10 or len(post)<5: return None
  pk=w[-1][4]; p1=w[0][4]
  b=[x for x in w if x[1]]; s=[x for x in w if not x[1]]
  bs=collections.Counter(); 
  for x in b: bs[x[2]]+=x[3]
  tot=sum(bs.values()) or 1e-9
  cr=crea.get(m)
  ult=[x for x in w if x[0]>t0+k*60-60]; previos={x[2] for x in w if x[0]<=t0+k*60-60}
  r=dict(ret=pk/p1, compradores=len(bs), vendedores=len({x[2] for x in s}), sol_compra=tot, sol_venta=sum(x[3] for x in s),
    ratio_bs=tot/(sum(x[3] for x in s)+0.01), top1=max(bs.values())/tot, bundle=sum(1 for x in b if x[0]-t0<=2),
    creador_vendio=int(any(x[2]==cr for x in s)), repetidos=sum(1 for c in collections.Counter(x[2] for x in b).values() if c>1)/max(len(bs),1),
    nuevos_ult=len({x[2] for x in ult if x[1]}-previos), trades_ult=len(ult), compra_media=tot/max(len(b),1),
    chicas=sum(1 for x in b if x[3]<0.1)/max(len(b),1), dd=pk/max(x[4] for x in w))
  y=0
  for x in post:
    if x[0]>t0+86400: break
    if x[4]>=3*pk: y=1;break
    if x[4]<0.5*pk: break
  return r,y
for k in (2,5,10,20):
  F=[(m,)+rr for m in tr if m in nac for rr in [rasgos(m,k)] if rr]
  A=[f for f in F if nac[f[0]]<CORTE]; B=[f for f in F if nac[f[0]]>=CORTE]
  print(f'\n== minuto {k} de vida: vivos {len(F)} (aprende {len(A)}, prueba {len(B)}) | x3 desde ahí antes de -50 %: {100*sum(f[2] for f in F)/len(F):.1f} %')
  for v in F[0][1]:
    def ter(S):
      xs=sorted(((f[1][v],f[2]) for f in S),key=lambda t:t[0]); k3=len(xs)//3
      return [100*sum(y for _,y in t)/max(len(t),1) for t in (xs[:k3],xs[k3:2*k3],xs[2*k3:])], (xs[k3][0],xs[2*k3][0])
    ta,ca=ter(A); tb,_=ter(B)
    ok=ta.index(max(ta))==tb.index(max(tb)) and max(ta)>=1.5*max(min(ta),0.5) and max(tb)>=1.5*max(min(tb),0.5)
    print(f'   {v:14} aprende {ta[0]:5.1f}/{ta[1]:5.1f}/{ta[2]:5.1f}  prueba {tb[0]:5.1f}/{tb[1]:5.1f}/{tb[2]:5.1f}  cortes(aprende) {ca[0]:.3g}|{ca[1]:.3g}{"  <== se repite" if ok else ""}')
print('\n######## SIMULACIÓN (cortes aprendidos 4-7 dic, prueba 8-10 dic sin cambiarlos). Entrada: 1.er trade >= 5 s después del minuto k. 20 USD, 6 %')
import itertools
def sim(m,k,tp,pi,lat=5):
  L=tr[m]; t0=nac[m]; e=[x for x in L if x[0]>=t0+k*60+lat]
  if not e: return None
  p=e[0][4]
  for x in e[1:]:
    if x[0]>e[0][0]+86400: break
    if x[4]>=tp*p: return tp
    if x[4]<pi*p: return min(x[4]/p,pi)
  return min(e[-1][4]/p,tp)
for k in (2,5):
  F=[(m,)+rr for m in tr if m in nac for rr in [rasgos(m,k)] if rr]
  A=[f for f in F if nac[f[0]]<CORTE]; B=[f for f in F if nac[f[0]]>=CORTE]
  def corte(v,q): xs=sorted(f[1][v] for f in A); return xs[int(q*len(xs))]
  C={'repetidos':('>',corte('repetidos',2/3)),'bundle':('<',corte('bundle',1/3)+0.5),'trades_ult':('>',corte('trades_ult',2/3)),'chicas':('>',corte('chicas',2/3)),'top1':('>',corte('top1',2/3)),'compra_media':('<',corte('compra_media',1/3))}
  ok=lambda f,v: (f[1][v]>C[v][1]) if C[v][0]=='>' else (f[1][v]<C[v][1])
  for n in (1,2,3):
    for comb in itertools.combinations(C,n):
      for tp,pi in ((2,0.65),(3,0.5),(5,0.5)):
        out=[]
        for nom,S in (('aprende',A),('PRUEBA',B)):
          sel=sorted([f for f in S if all(ok(f,v) for v in comb)],key=lambda f:nac[f[0]])
          R=[r for r in (sim(f[0],k,tp,pi) for f in sel) if r is not None]; R=[20*(r*0.94-1) for r in R]
          if len(R)<15: out=None;break
          u=sorted(R,reverse=True); h=len(R)//2
          out.append(f"{nom}: n {len(R)} acierto {100*sum(z>0 for z in R)/len(R):.0f} % neto {sum(R):+.0f} s3 {sum(u[3:]):+.0f} mit {sum(R[:h]):+.0f}/{sum(R[h:]):+.0f}")
        if out and '+' in out[1].split('neto ')[1][:2] and '+' in out[0].split('neto ')[1][:2]:
          print(f"min {k} {'+'.join(comb)} TP x{tp}/{int((pi-1)*100)} | "+" | ".join(out))
print('(solo se listan combinaciones positivas en aprendizaje Y en prueba)')
print('\n######## SALIDA QUE DEJA CORRER: piso -50 %; desde x2, vende si cae 40 % desde el máximo (trades reales, 24 h)')
def trail(m,k,lat=5):
  L=tr[m]; t0=nac[m]; e=[x for x in L if x[0]>=t0+k*60+lat]
  if not e: return None
  p=e[0][4]; mx=p
  for x in e[1:]:
    if x[0]>e[0][0]+86400: break
    q=x[4]; mx=max(mx,q)
    if mx<2*p and q<0.5*p: return min(q/p,0.5)
    if mx>=2*p and q<0.6*mx: return q/p
  return e[-1][4]/p
k=2
F=[(m,)+rr for m in tr if m in nac for rr in [rasgos(m,k)] if rr]
A=[f for f in F if nac[f[0]]<CORTE]; B=[f for f in F if nac[f[0]]>=CORTE]
def corte(v,q): xs=sorted(f[1][v] for f in A); return xs[int(q*len(xs))]
ct,cc=corte('trades_ult',2/3),corte('chicas',2/3)
for nombre,filt in (('BASE sin filtro',lambda f:True),('trades_ult+chicas',lambda f:f[1]['trades_ult']>ct and f[1]['chicas']>cc)):
  for nom,S in (('aprende',A),('PRUEBA',B)):
    R=[r for r in (trail(f[0],k) for f in sorted(S,key=lambda f:nac[f[0]]) if filt(f)) if r is not None]; R=[20*(min(r,50)*0.94-1) for r in R]
    u=sorted(R,reverse=True); h=len(R)//2
    print(f"min 2 {nombre:18} {nom:8}: n {len(R)} acierto {100*sum(z>0 for z in R)/len(R):.0f} % neto {sum(R):+.0f} s3 {sum(u[3:]):+.0f} mitades {sum(R[:h]):+.0f}/{sum(R[h:]):+.0f} | mejores {[round(z) for z in u[:3]]}")
