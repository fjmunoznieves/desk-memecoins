# Revisión diaria automática (Fran 31-dic 04:01 Col: "esta revisión no es constante").
# 1) actualiza lista de tokens reales (par DexScreener) 2) re-mide tranquilos, variables y rastro (re-vistas)
# aprendiendo con días viejos y probando con los últimos 10 días. Escribe datos/estudios/autoajuste/AAAAMMDD.txt
import json,os,sys,time,urllib.request,io,contextlib,datetime as D,csv
csv.field_size_limit(10**9)
DSF="datos/estudios/autoajuste/ds_pob.json"; os.makedirs("datos/estudios/autoajuste",exist_ok=True)
ds=set(json.load(open(DSF))) if os.path.exists(DSF) else set()
vis=set(json.load(open(DSF+".vistos"))) if os.path.exists(DSF+".vistos") else set()
E=[r for r in csv.DictReader(open("datos/frente_w_evaluados.tsv"),delimiter="\t") if r["poblacion"]=="1"]
pend=sorted({(r["cadena"],r["token"]) for r in E if r["token"] not in vis})
for cad in ("solana","bsc","robinhood"):
    L=[t for c,t in pend if c==cad]
    for i in range(0,len(L),30):
        ch=L[i:i+30]
        for k in range(3):
            try:
                req=urllib.request.Request(f"https://api.dexscreener.com/tokens/v1/{cad}/{','.join(ch)}",headers={"User-Agent":"desk-estudio"})
                for p in json.load(urllib.request.urlopen(req,timeout=30)):
                    ds.add(p["baseToken"]["address"].lower())
                vis.update(ch); break
            except Exception: time.sleep(3)
        time.sleep(.3)
json.dump(sorted(ds),open(DSF,"w")); json.dump(sorted(vis),open(DSF+".vistos","w"))
hoy=D.datetime.now(D.UTC); corte=(hoy-D.timedelta(days=10)).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
out=io.StringIO()
print(f"AUTOAJUSTE {hoy:%Y-%m-%d %H:%M} UTC | aprende < {D.datetime.fromtimestamp(corte,D.UTC):%d-%m} <= prueba | tokens reales {len(ds)}",file=out)
# 1-ene (Fran): + auto_reglas_vivas.py = W-R, RH minuto 1 y papel compradores (solo sugerencias, no cambia reglas en vivo)
for s in ("scripts/auto_reales_vars.py","scripts/auto_rastro.py","scripts/auto_tranq_rug.py","scripts/auto_reglas_vivas.py"):
    src=open(s).read().replace("__DSF__",DSF).replace("__CORTE__",str(corte))
    with contextlib.redirect_stdout(out):
        try: exec(compile(src,s,"exec"),{"__name__":"__main__"})
        except Exception as e: print("FALLA",s,repr(e))
open(f"datos/estudios/autoajuste/{hoy:%Y%m%d}.txt","w").write(out.getvalue()); print(out.getvalue())
