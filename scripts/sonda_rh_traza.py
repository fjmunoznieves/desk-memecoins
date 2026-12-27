"""Sonda SOLO LECTURA: traza (debug_traceCall) de la compra simulada en pools RH que revierten, para ver qué contrato la rechaza."""
import json, sys
sys.path.insert(0, "scripts")
import rh_swap as S
d = json.load(open("datos/estudios/rh_bot/sonda_swap.json"))
b, _ = S.rpc("eth_blockNumber", []); b = int(b, 16)
out = []
def hondo(c, prof=0, acc=None):
    acc = acc if acc is not None else []
    acc.append((prof, c.get("type"), c.get("to"), (c.get("input") or "")[:10], c.get("error"), (c.get("output") or "")[:74]))
    for x in c.get("calls", []) or []: hondo(x, prof + 1, acc)
    return acc
for x in [y for y in d if y["estado"] == "compra_falla"][-3:]:
    k = S.poolkey(x["pool"], max(b - 400000, 0))
    to, val, data = S.orden_compra(k, 6 * 10 ** 15)
    sl, e0 = S.rpc("eth_getStorageAt", [S.PM, x["pool"], "latest"])
    t, e = S.rpc("debug_traceCall", [{"from": S.FALSO, "to": to, "value": hex(val), "data": data, "gas": hex(3_000_000)}, "latest",
                                    {"tracer": "callTracer", "stateOverrides": {S.FALSO: {"balance": hex(10 ** 20)}}}])
    r = {"pool": x["pool"], "key": k, "err": str(e)[:200], "pool_slot0": sl}
    if t: r["traza"] = [z for z in hondo(t) if z[4]][:12]
    out.append(r); print(json.dumps(r)[:1500])
json.dump(out, open("datos/estudios/rh_bot/sonda_traza.json", "w"), indent=1)
