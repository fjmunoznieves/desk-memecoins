"""Prueba SOLO LECTURA de scripts/rh_swap.py sobre los pools de las últimas señales RH minuto 1 (papel).
Simula la compra+venta en el bloque de la señal (como entraría el bot) y también ahora."""
import csv, json, sys, calendar, time
sys.path.insert(0, "scripts")
import rh_swap as S
R = [r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t")][-40:]
b, _ = S.rpc("eth_blockNumber", []); b = int(b, 16)
def ts(n):
    x, _ = S.rpc("eth_getBlockByNumber", [hex(n), False]); return int(x["timestamp"], 16)
def bloque_de(t):
    lo, hi = max(b - 2_000_000, 0), b
    while lo < hi:
        m = (lo + hi) // 2
        if ts(m) < t: lo = m + 1
        else: hi = m
    return lo
out = []
for r in R:
    k = S.poolkey(r["pool"], max(b - 400000, 0))
    if not k: out.append({"pool": r["pool"], "estado": "sin_key"}); continue
    if k[0] != S.ETH: out.append({"pool": r["pool"], "estado": "no_eth", "key": k}); continue
    t = calendar.timegm(time.strptime(r["t_senal_utc"][:19], "%Y-%m-%d %H:%M:%S"))
    bl = bloque_de(t + 3)
    res = S.simular_ida_vuelta(k, 6 * 10 ** 15, hex(bl))
    ahora = S.simular_ida_vuelta(k, 6 * 10 ** 15)
    res.update(bloque=bl, ahora=ahora.get("estado"), pool=r["pool"], contrato=r["contrato"], t=r["t_senal_utc"],
               granja=r["t_senal_utc"][15] == "9", hooks=k[4], fee=k[2], motivo=r["motivo"], mult=r["mult"])
    out.append(res); print(json.dumps(res)[:400])
json.dump(out, open("datos/estudios/rh_bot/sonda_swap.json", "w"), indent=1)
