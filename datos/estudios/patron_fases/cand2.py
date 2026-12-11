# Candidatos minuto a minuto alrededor de cada nivel; solo datos del pasado en las variables.
import pickle,bisect,time,numpy as np,collections
S='/tmp/claude-0/-home-user/9c5abfb8-2fa7-59c9-af62-7af34d35aefe/scratchpad/'
T=pickle.load(open(S+'niv/T.pkl','rb'))
niv_v=set()
import gzip,json,glob
for f in glob.glob(S+'niv/v*.gz'):
  for line in gzip.open(f,'rt'): niv_v.add(json.loads(line)['tok'])
LV=[1e5,2e5,3e5,5e5,1e6,2e6]
TPS=[1.2,1.3,1.5,2.0,3.0,5.0]; PISOS=[0.8,0.65,0.5]
D0=1794960000
rows=[]; outs=[]
for tok,x in T.items():
  if tok in niv_v: continue   # lista elegida por resultado: fuera
  t=np.array(x['t']);c=np.array(x['c']);v=np.array(x['vol']);n=len(c)
  for L in LV:
    idx=np.nonzero(c>=0.5*L)[0]
    if not len(idx): continue
    i0=idx[0]
    if i0<20 or t[i0]<D0: continue
    cr=np.nonzero(c[i0:]>=L)[0]; ic=i0+cr[0] if len(cr) else None
    fin_c=(ic+21) if ic is not None else i0+121
    for k in range(i0,min(fin_c,n-2)):
      if t[k]-t[k-20]>1500: continue
      if c[k]>=1.5*L: continue
      j5=k-5; j20=k-20
      f=dict(dist=c[k]/L, r1=c[k]/c[k-1], r5=c[k]/c[j5], r20=c[k]/c[j20], v5=v[j5+1:k+1].sum()/L, v20=v[j20+1:k+1].sum()/L,
             maxprev=c[:i0].max()/L, edad=(t[k]-t[0])/3600, dd20=c[k]/c[j20:k+1].max(), min0=(t[k]-t[i0])/60,
             acc=(v[j5+1:k+1].sum()+1)/(v[j20+1:k+1].sum()/4+1), verdes5=int((np.diff(c[j5:k+1])>0).sum()), rango5=(c[j5:k+1].max()-c[j5:k+1].min())/c[k], r60=c[k]/c[max(k-60,0)], cruzo=int(ic is not None and k>=ic), mincruce=((t[k]-t[ic])/60 if ic is not None and k>=ic else -1))
      pe=c[k+1]; fin=bisect.bisect_left(t,t[k]+86400); fin=min(fin,n)
      fut=c[k+2:fin]
      o=[]
      for tp in TPS:
        for ps in PISOS:
          a=np.nonzero(fut>=tp*pe)[0]; b=np.nonzero(fut<ps*pe)[0]
          ia=a[0] if len(a) else 10**9; ib=b[0] if len(b) else 10**9
          if ia==10**9 and ib==10**9: m=min(c[fin-1]/pe,5.0)
          elif ia<ib: m=tp
          else: m=fut[ib]/pe
          o.append(20*(m*0.94-1))
      rows.append((tok,L,k,time.strftime('%m-%d',time.gmtime(t[k])),*f.values())); outs.append(o)
cols=['tok','L','k','dia']+list(f.keys())
import pandas as pd
df=pd.DataFrame(rows,columns=cols); O=np.array(outs,dtype=np.float32)
df.to_pickle('cand2.pkl'); np.save('outs2.npy',O)
print(len(df), df.tok.nunique(), df.groupby('L').tok.nunique().to_dict(), df.dia.min(), df.dia.max())
