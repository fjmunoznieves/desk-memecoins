# Búsqueda diaria en GitHub (Fran 31-dic 04:24 Col): repos nuevos o actualizados en 7 días por categoría. Solo lista; no instala ni conecta nada.
import subprocess,json,datetime as D,time,os
Q={"rug/estafa":["rug pull detector solana","rugpull detector evm token"],"bundles":["bundle detector pump.fun","block0 bundler"],
"fondeo/billetera madre":["funding cluster wallet solana","mother wallet sybil"],"creador serial":["serial rugger dev wallet"],
"venta simulada":["honeypot checker simulate sell","jupiter quote sell simulation memecoin"],"robinhood":["robinhood chain memecoin","pons launchpad"],
"primeros minutos":["pump.fun early prediction","memecoin launch prediction"],"holders/presión":["holder growth memecoin","buy sell pressure memecoin"],
"lavado volumen":["wash trading detector dex"],"backtest":["memecoin backtest","pumpswap backtest"],"salidas":["trailing stop memecoin bot"],
"academico":["memecoin dataset paper"]}
hoy=D.datetime.now(D.UTC); desde=(hoy-D.timedelta(days=7)).strftime("%Y-%m-%d"); L=[f"BÚSQUEDA GIT {hoy:%Y-%m-%d} (repos con cambios desde {desde})"]
for cat,qs in Q.items():
    vis=set(); L.append(f"\n[{cat}]")
    for q in qs:
        try:
            out=subprocess.run(["gh","api","-X","GET","search/repositories","-f",f"q={q} pushed:>{desde}","-f","sort=updated","-q",'.items[:6][]|[.full_name,(.stargazers_count|tostring),.pushed_at[:10],((.description//"")[:110])]|@tsv'],capture_output=True,text=True,timeout=60).stdout
            for l in out.splitlines():
                n=l.split("\t")[0]
                if n not in vis: vis.add(n); L.append("  "+l.replace("\t"," | "))
        except Exception as e: L.append(f"  error {e}")
        time.sleep(7)
os.makedirs("datos/estudios/autoajuste",exist_ok=True); open(f"datos/estudios/autoajuste/git_{hoy:%Y%m%d}.txt","w").write("\n".join(L)+"\n"); print("\n".join(L))
