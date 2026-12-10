"""Quién compra: por token pump.fun (curva, cotizado en SOL), rasgos de compradores hasta el minuto k de vida; resultado desde el precio en k.
Solo trades buy/sell de la curva y ps_* con sol<=200 (los pools no-SOL dan montos irreales)."""
import gzip,json,glob,collections,pickle,calendar
OUT='/tmp/claude-0/-home-user/9c5abfb8-2fa7-59c9-af62-7af34d35aefe/scratchpad/billeteras/trades_limpios.pkl'
tr=collections.defaultdict(list); crea={}; nac={}; vis=set()
for fn in sorted(glob.glob('/tmp/rama_solana/solana_min/2026-*/*.jsonl.gz')):
  try:
    for l in gzip.open(fn,'rt'):
      d=json.loads(l); m=d.get('mint'); tx=d.get('txType')
      if tx=='create': nac[m]=d['t']; crea[m]=d.get('traderPublicKey'); continue
      if tx not in('buy','sell','ps_buy','ps_sell') or m not in nac: continue   # solo tokens con nacimiento visto
      s=d.get('sig')
      if s in vis: continue
      vis.add(s)
      sol=d.get('sol') or 0; p=d.get('precio')
      if not p or sol>200: continue
      if d['t']-nac[m]>86400: continue
      tr[m].append((d['t'],tx in('buy','ps_buy'),d.get('trader'),sol,p))
  except (EOFError,OSError,ValueError): pass
  if len(vis)>4_000_000: vis=set()
for m in tr: tr[m].sort()
pickle.dump(dict(tr=dict(tr),crea=crea,nac=nac),open(OUT,'wb'))
print('tokens con nacimiento',len(nac),'con trades',len(tr))
