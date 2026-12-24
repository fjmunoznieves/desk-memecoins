"""Prueba de la simulación de venta (solo lectura) sobre los contratos de la regla RH minuto 1: en vivo y en el historial."""
import csv, json, os, sys, collections
os.environ["MINUTOS"] = "0"
src = open("scripts/rh_min1_papel.py").read().split("est = json.load")[0]
exec(src)
filas = list(csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t"))
out = []
for f in filas:
    out.append(dict(origen="vivo", contrato=f["contrato"], motivo=f.get("motivo", ""), usd20=f.get("usd20", ""), sim=sim_venta(f["contrato"])))
H = "datos/estudios/fran23/rh_regla_min1_entradas.tsv"
if os.path.exists(H):
    for f in csv.DictReader(open(H), delimiter="\t"):
        out.append(dict(origen="hist", contrato=f["contrato"], motivo=f["salida_tp2"], usd20=f["usd20_tp2"], sim=sim_venta(f["contrato"])))
os.makedirs("datos/estudios/fran23", exist_ok=True)
json.dump(out, open("datos/estudios/fran23/sim_rh.json", "w"))
c = collections.Counter((o["origen"], o["sim"].split(":")[0], o["motivo"]) for o in out)
for k, v in sorted(c.items()): print(k, v)
