# Estudio 18-nov..9-dic (aprende) -> reglas congeladas -> aplicar SIN cambios a 10-dic en adelante.
# Patrón A (atrapa >= RMIN de los que subieron) + descartes aprendidos de los marcados que NO suben (recall >= RMIN-0,10).
# Entradas y salidas: las elige la búsqueda (rejilla TP x PISO), criterio = neto sin top3 en el periodo de estudio.
import pandas as pd,numpy as np,pickle,sys,json
df=pd.read_pickle('cand2.pkl'); O=np.load('outs2.npy')
G=set(json.load(open('granjas.json'))); OLD=set(json.load(open('toks_estudio_v1.json')))
_m=(~df.tok.isin(G)).values; df=df[_m].reset_index(drop=True); O=O[_m]
_d0=df.groupby('tok').dia.transform('min'); _m=(df.tok.isin(OLD)|(_d0>='12-10')).values; df=df[_m].reset_index(drop=True); O=O[_m]
T=pickle.load(open('../niv/T.pkl','rb'))
TPS=[1.2,1.3,1.5,2.0,3.0,5.0]; PISOS=[0.8,0.65,0.5]; EX=[(a,b) for a in TPS for b in PISOS]
F=['dist','r1','r5','r20','r60','v5','v20','acc','verdes5','rango5','maxprev','edad','dd20','min0']
NOM=dict(dist='% del nivel',r1='subida 1 min',r5='subida 5 min',r20='subida 20 min',r60='subida 60 min',v5='vol 5 min/nivel',v20='vol 20 min/nivel',acc='aceleración vol',verdes5='velas verdes de 5',rango5='rango 5 min',maxprev='máx previo/nivel',edad='edad h',dd20='caída desde máx 20 min',min0='min desde tocar 50 %')
CORTE=sys.argv[2] if len(sys.argv)>2 else '2026-12-10'
RMIN=float(sys.argv[1]) if len(sys.argv)>1 else 0.65
gan={}
for (tok,L),g in df.groupby(['tok','L']):
  x=T[tok]; t=np.array(x['t']); c=np.array(x['c']); i0=int(g.k.iloc[g.min0.values.argmin()])
  fin=np.searchsorted(t,t[i0]+86400)
  gan[(tok,L)]=next((k for k in range(i0,min(fin,len(c)-1)) if c[k]>=L and c[k+1]>=L),None)
df['ic']=[gan[(a,b)] for a,b in zip(df.tok,df.L)]; df['win']=df.ic.notna(); df['antes']=df.win&(df.k<df.ic.fillna(10**9))
# día del token = día de su 1.er toque del 50 % (para que un token no quede partido entre estudio y prueba)
d0=df.groupby(['tok','L']).dia.min().rename('dia0'); df=df.join(d0,on=['tok','L'])
def first(d,m):
  g=d.g.values[m]
  if not len(g): return None
  _,fi=np.unique(g,return_index=True); return np.nonzero(m)[0][fi]
def mask(d,cs):
  m=np.ones(len(d),bool)
  for f,op,v in cs: m&=(d[f].values>=v) if op=='>=' else (d[f].values<v)
  return m
def resumen(d,o,cs,e,nwin,et):
  idx=first(d,mask(d,cs))
  if idx is None: return f"   {et}: 0 marcados | subieron {nwin}"
  s=d.loc[idx].copy(); s['z']=o[idx,e]
  dias=sorted(s.dia0.unique()); mid=dias[len(dias)//2] if dias else None; dp=s.groupby('dia0').z.sum()
  s3=np.sort(s.z.values)[::-1][3:].sum()
  m1=s[s.dia0<mid].z.sum() if len(dias)>1 else float('nan'); m2=s[s.dia0>=mid].z.sum()
  return (f"   {et}: marca {len(s)} | atrapa {int(s.antes.sum())}/{nwin} que subieron ({(s.antes.sum()/nwin*100 if nwin else 0):.0f} %), NO suben {int((~s.win).sum())}, ya cruzados {int((s.win&~s.antes).sum())}"
          f" | +{s.z[s.z>0].sum():.0f}/{s.z[s.z<0].sum():.0f} neto {s.z.sum():+.0f} s3 {s3:+.0f} | mitades por día {m1:+.0f}/{m2:+.0f} | días+ {(dp>0).sum()}/{len(dp)}"), s
out=[]; congel={}
for L in sorted(df.L.unique()):
  m0=(df.L==L).values; D=df[m0].reset_index(drop=True); OO=O[m0]
  ma=(D.dia0<CORTE).values; d=D[ma].reset_index(drop=True); o=OO[ma]; d['g']=pd.factorize(d.tok)[0]
  dt=D[~ma].reset_index(drop=True); ot=OO[~ma]; dt['g']=pd.factorize(dt.tok)[0]
  nwin=d.groupby('tok').win.first().sum(); ntok=d.tok.nunique()
  nwin_t=dt.groupby('tok').win.first().sum() if len(dt) else 0
  conds=[]
  for f in F:
    for v in np.unique(np.quantile(d[f],np.linspace(.05,.95,19))): conds+=[(f,'>=',float(v)),(f,'<',float(v))]
  def ev(cs,rmin):
    idx=first(d,mask(d,cs))
    if idx is None or len(idx)<20: return None
    rec=d.antes.values[idx].sum()/nwin
    if rec<rmin: return None
    return max(((np.sort(o[idx,e])[::-1][3:].sum(),e) for e in range(len(EX))))
  cs=[];cur=None
  for _ in range(3):
    best=None
    for c in conds:
      r=ev(cs+[c],RMIN)
      if r and (best is None or r[0]>best[0][0]): best=(r,cs+[c])
    if not best or (cur and best[0][0]<=cur[0][0]): break
    cur=best; cs=best[1]
  if not cur: out.append(f"\n== {L/1e3:.0f}k | nada cumple recall {RMIN:.0%}"); continue
  A=list(cs); curB=cur
  for _ in range(3):
    best=None
    for f,op,v in conds:
      c=(f,'<' if op=='>=' else '>=',v)
      r=ev(cs+[c],RMIN-0.10)
      if r and (best is None or r[0]>best[0][0]): best=(r,cs+[c])
    if not best or best[0][0]<=curB[0][0]: break
    curB=best; cs=best[1]
  e=curB[0][1]
  congel[f"{L/1e3:.0f}k"]=dict(patron=A,descartes=cs[len(A):],tp=EX[e][0],piso=EX[e][1])
  out.append(f"\n== {L/1e3:.0f}k | estudio {d.dia0.min()}..{d.dia0.max()}: {ntok} tokens, {nwin} subieron | prueba {CORTE}+: {dt.tok.nunique()} tokens, {nwin_t} subieron")
  out.append("   PATRÓN: "+" y ".join(f"{NOM[f]} {op} {v:.3g}" for f,op,v in A))
  out.append("   DESCARTES (aprendidos de los que no suben): "+(" y ".join(f"{NOM[f]} {op} {v:.3g}" for f,op,v in cs[len(A):]) or 'ninguno mejora'))
  out.append(f"   SALIDA elegida por la búsqueda: TP x{EX[e][0]} / piso {int((EX[e][1]-1)*100)} %")
  r1=resumen(d,o,cs,e,nwin,'ESTUDIO (dentro de muestra)'); out.append(r1[0] if isinstance(r1,tuple) else r1)
  if len(dt):
    r2=resumen(dt,ot,cs,e,nwin_t,'PRUEBA sin cambios'); out.append(r2[0] if isinstance(r2,tuple) else r2)
    if isinstance(r2,tuple):
      s=r2[1].sort_values('z',ascending=False)
      for _,r in s.head(8).iterrows():
        out.append(f"      {r.dia0} {T[r.tok]['sym'][:12]:12s} {r.tok} entra {r.dist*L/1e3:.0f}k {'SUBE' if r.antes else ('no sube' if not r.win else 'ya cruzado')} {r.z:+.1f} USD")
  else: out.append("   PRUEBA: sin tokens con velas desde "+CORTE)
txt="\n".join(out); print(txt)
open(f'reglas_limpio_r{int(RMIN*100)}.json','w').write(json.dumps(congel,indent=1))
