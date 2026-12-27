"""27-dic sonda solo lectura: por qué falla la venta simulada (venta_falla) en señales de granja. Para cada pool con bot_sim
venta_falla (o todas las granja de hoy): simula compra+venta ahora con distintos montos y guarda el error completo."""
import csv, json, sys
sys.path.insert(0, "scripts"); import rh_swap as RS
F = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f.get("bot_sim")]
out = []
for f in F[-25:]:
    lat = int(RS.rpc("eth_blockNumber", [])[0], 16)
    k = None
    for back in (20000, 100000, 400000, 1500000):
        try: k = RS.poolkey(f["pool"], max(0, lat - back))
        except Exception: k = None
        if k: break
    if not k: out.append(dict(t=f["t_senal_utc"], tok=f["contrato"], bot_sim=f["bot_sim"], err="sin_key")); continue
    for eth in (6 * 10 ** 15, 10 ** 15, 10 ** 14):
        r = RS.simular_ida_vuelta(k, eth)
        out.append(dict(t=f["t_senal_utc"], tok=f["contrato"], bot_sim=f["bot_sim"], motivo=f["motivo"], eth=eth,
                        estado=r.get("estado"), ida_vuelta=r.get("ida_vuelta"), detalle=r.get("detalle"), tokens=r.get("tokens")))
        print(out[-1], flush=True)
json.dump(out, open("datos/estudios/rh_bot/sonda_venta.json", "w"), indent=1)
