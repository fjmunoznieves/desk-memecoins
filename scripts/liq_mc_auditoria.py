import csv,json,time,urllib.request,sys
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"desk"}),timeout=20))
        except Exception as e: time.sleep(5+6*i)
R=[r for r in csv.DictReader(open("datos/liq_mc_100_200.tsv"),delimiter="\t") if r["estado"]=="medido"]
# 17-dic: incremental (la corrida completa pasaba de 60 min y un corte dejaba el archivo truncado): solo audita tokens nuevos y añade
import os
hechos = set()
if os.path.exists(sys.argv[1]): hechos = {l.split("\t")[0] for l in open(sys.argv[1]).read().splitlines()[1:]}
nuevo = not hechos
w=open(sys.argv[1],"a")
if nuevo: w.write("token\tsym\tts\tusd\tmax_x\tliq_mc\tdex\tpool_creado\treserva_hoy\tvol_ent\tvol10_prev\n")
for r in R:
    if r["token"] in hechos: continue
    ts=int(float(r["ts"])); pool=r["pool"]
    g=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}?include=dex") or {}
    a=(g.get("data") or {}).get("attributes",{}); dex=(((g.get("data") or {}).get("relationships",{}).get("dex") or {}).get("data") or {}).get("id")
    time.sleep(2.1)
    o=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&before_timestamp={ts+600}&limit=30") or {}
    L=sorted((o.get("data") or {}).get("attributes",{}).get("ohlcv_list",[]))
    ent=[c for c in L if c[0]>=ts][:1]; prev=[c for c in L if ts-600<=c[0]<ts]
    w.write("\t".join(map(str,[r["token"],r["sym"],ts,round(20*float(r["res_tp2_m50"]),2),r["max_x"],r["liq_mc"],dex,a.get("pool_created_at",""),a.get("reserve_in_usd"),ent[0][5] if ent else "",round(sum(c[5] for c in prev))]))+"\n"); w.flush()
    time.sleep(2.1)
