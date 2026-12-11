# Aplica las reglas CONGELADAS (reglas_18nov_9dic_r65.json) SIN re-buscar.
# Grupo A: tokens NUEVOS (no estaban en el estudio) con dia0 6..9 dic -> fuera de muestra por token.
# Grupo B: todos los tokens con dia0 >= 10 dic -> fuera de muestra por fecha.
import pandas as pd,numpy as np,pickle,sys,json
R=sys.argv[1] if len(sys.argv)>1 else 'reglas_18nov_9dic_r65.json'
reg=json.load(open(R)); old=set(json.load(open('toks_estudio_v1.json')))
df=pd.read_pickle('cand2.pkl'); O=np.load('outs2.npy'); _m=(~df.tok.isin(set(json.load(open('granjas.json'))))).values; df=df[_m].reset_index(drop=True); O=O[_m]; T=pickle.load(open('../niv/T.pkl','rb'))
TPS=[1.2,1.3,1.5,2.0,3.0,5.0]; PISOS=[0.8,0.65,0.5]; EX=[(a,b) for a in TPS for b in PISOS]
gan={}
for (tok,L),g in df.groupby(['tok','L']):
  x=T[tok]; t=np.array(x['t']); c=np.array(x['c']); i0=int(g.k.iloc[g.min0.values.argmin()])
  fin=np.searchsorted(t,t[i0]+86400)
  gan[(tok,L)]=next((k for k in range(i0,min(fin,len(c)-1)) if c[k]>=L and c[k+1]>=L),None)
df['ic']=[gan[(a,b)] for a,b in zip(df.tok,df.L)]; df['win']=df.ic.notna(); df['antes']=df.win&(df.k<df.ic.fillna(10**9))
d0=df.groupby(['tok','L']).dia.min().rename('dia0'); df=df.join(d0,on=['tok','L'])
def mask(d,cs):
  m=np.ones(len(d),bool)
  for f,op,v in cs: m&=(d[f].values>=v) if op=='>=' else (d[f].values<v)
  return m
tot={'A':[],'B':[]}
for L in sorted(df.L.unique()):
  k=f"{L/1e3:.0f}k"
  if k not in reg: continue
  r=reg[k]; cs=[tuple(c) for c in r['patron']+r['descartes']]; e=EX.index((r['tp'],r['piso']))
  m0=(df.L==L).values; D=df[m0].reset_index(drop=True); OO=O[m0]
  print(f"\n== {k} | regla congelada, salida TP x{r['tp']} / piso {int((r['piso']-1)*100)} %")
  for gname,gm in (('A tokens nuevos 6-9 dic',((D.dia0>='12-06')&(D.dia0<'12-10')&~D.tok.isin(old)).values),('B desde 10-dic',(D.dia0>='12-10').values)):
    d=D[gm].reset_index(drop=True); o=OO[gm]
    nt=d.tok.nunique(); nw=d.groupby('tok').win.first().sum() if nt else 0
    m=mask(d,cs) if len(d) else np.zeros(0,bool)
    if not m.any(): print(f"   {gname}: {nt} tokens, {nw} subieron | marca 0"); continue
    s=d[m].groupby('tok').head(1).copy(); s['z']=o[s.index,e]
    tot[gname[0]].append(s.assign(L=k))
    dp=s.groupby('dia0').z.sum(); s3=np.sort(s.z.values)[::-1][3:].sum()
    print(f"   {gname}: {nt} tokens, {nw} subieron | marca {len(s)}, atrapa {int(s.antes.sum())}, NO suben {int((~s.win).sum())}, ya cruzados {int((s.win&~s.antes).sum())}"
          f" | +{s.z[s.z>0].sum():.0f}/{s.z[s.z<0].sum():.0f} neto {s.z.sum():+.1f} s3 {s3:+.1f} | días+ {(dp>0).sum()}/{len(dp)} {dict(dp.round(1))}")
    for _,x in s.sort_values('z',ascending=False).head(4).iterrows():
      print(f"      {x.dia0} {T[x.tok]['sym'][:12]:12s} {x.tok} entra {x.dist*L/1e3:.0f}k {'SUBE' if x.antes else ('no sube' if not x.win else 'ya cruzado')} {x.z:+.1f}")
for g,l in tot.items():
  if not l: continue
  s=pd.concat(l); s3=np.sort(s.z.values)[::-1][3:].sum(); dp=s.groupby('dia0').z.sum()
  print(f"\nTOTAL grupo {g}: n{len(s)} | +{s.z[s.z>0].sum():.0f}/{s.z[s.z<0].sum():.0f} neto {s.z.sum():+.1f} s3 {s3:+.1f} | días+ {(dp>0).sum()}/{len(dp)}")
allm=pd.concat([x for l in tot.values() for x in l]) if any(tot.values()) else None
if allm is not None: allm[['tok','L','dia0','z','antes','win']].assign(g=[('A' if d<'12-10' else 'B') for d in allm.dia0]).to_pickle('aplicar_marcados_limpio.pkl')
