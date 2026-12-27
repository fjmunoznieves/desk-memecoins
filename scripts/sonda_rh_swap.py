"""Prueba SOLO LECTURA de scripts/rh_swap.py sobre los pools de las últimas señales RH minuto 1 (papel)."""
import csv, json, sys
sys.path.insert(0, "scripts")
import rh_swap as S
R = [r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t")][-40:]
b, _ = S.rpc("eth_blockNumber", []); b = int(b, 16)
out = []
for r in R:
    k = S.poolkey(r["pool"], max(b - 400000, 0))
    if not k: out.append({"pool": r["pool"], "estado": "sin_key"}); continue
    if k[0] != S.ETH: out.append({"pool": r["pool"], "estado": "no_eth", "key": k}); continue
    res = S.simular_ida_vuelta(k, 6 * 10 ** 15)   # ~20 USD con ETH a ~3.300
    res.update(pool=r["pool"], contrato=r["contrato"], t=r["t_senal_utc"], granja=r["t_senal_utc"][15] == "9", hooks=k[4], fee=k[2])
    out.append(res); print(json.dumps(res)[:300])
json.dump(out, open("datos/estudios/rh_bot/sonda_swap.json", "w"), indent=1)
