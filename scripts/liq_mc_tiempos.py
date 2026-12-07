"""liq>MC 100-200k: minutos de entrada -> x2 (cierre sostenido 2 velas) y entrada -> rug (cierre < x0,1), velas GT 1 min 24 h. Solo estudio (paper)."""
import csv,json,time,urllib.request,sys
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"desk"}),timeout=25))
        except Exception: time.sleep(5+6*i)
A={r["token"]:r for r in csv.DictReader(open("datos/estudios/integral/liq_mc_100_200_auditoria.tsv"),delimiter="\t")}
L=[r for r in csv.DictReader(open("datos/liq_mc_100_200.tsv"),delimiter="\t") if r["estado"]=="medido" and r["token"] in A]
L=[r for r in L if A[r["token"]]["dex"]!="fluxbeam" and float(A[r["token"]]["vol_ent"] or 0)>=500]
w=open(sys.argv[1],"w"); w.write("token\tsym\tusd\tmin_x2\tmin_rug\tvol_vela_x2\n")
for r in L:
    ts=int(float(r["ts"])); V={}
    for fin in (ts+1000*60, ts+86400+60):
        o=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{r['pool']}/ohlcv/minute?aggregate=1&before_timestamp={fin}&limit=1000") or {}
        for c in (o.get("data") or {}).get("attributes",{}).get("ohlcv_list",[]): V[c[0]]=c
        time.sleep(2.1)
    C=[V[k] for k in sorted(V) if ts<=k<=ts+86400]
    if len(C)<3: w.write(f"{r['token']}\t{r['sym']}\t{A[r['token']]['usd']}\t\t\t\n"); continue
    e=C[1][1] if len(C)>1 else C[0][4]; t0=C[1][0]
    mx=mr=vx=""
    for i in range(1,len(C)):
        if mx=="" and i+1<len(C) and C[i][4]>=2*e and C[i+1][4]>=2*e: mx=round((C[i+1][0]-t0)/60); vx=round(C[i+1][5])
        if mr=="" and C[i][4]<0.1*e: mr=round((C[i][0]-t0)/60)
    w.write(f"{r['token']}\t{r['sym']}\t{A[r['token']]['usd']}\t{mx}\t{mr}\t{vx}\n"); w.flush()
