"""26-dic mejora W-R (PHVA): venta simulada (solo lectura, eth_call) de los tokens W-R Robinhood con contrato limpio."""
import csv, json, os, collections
os.environ["MINUTOS"] = "0"
src = open("scripts/rh_min1_papel.py").read().split("est = json.load")[0]
exec(src)
C = [r for r in csv.DictReader(open("datos/estudios/t150/resultado_lista_wrtodo.tsv"), delimiter="\t") if r["cadena"] == "robinhood"]
out = [dict(token=r["token"], clase=r["clase"], sim=sim_venta(r["token"])) for r in C]
os.makedirs("datos/estudios/wr_mejora", exist_ok=True)
json.dump(out, open("datos/estudios/wr_mejora/sim_rh_wr.json", "w"))
print(collections.Counter((o["clase"], o["sim"].split(":")[0]) for o in out))
