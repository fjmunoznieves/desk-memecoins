"""Sonda SOLO LECTURA en vivo (27-dic): el RPC público de RH no guarda estado viejo, así que la compra+venta simulada
se prueba sobre pools NUEVOS mientras nacen: a ~60 s de edad (como entraría el bot) y a ~5 min. No firma ni gasta."""
import json, sys, time
sys.path.insert(0, "scripts")
import rh_swap as S
FIN = time.time() + 25 * 60
b, _ = S.rpc("eth_blockNumber", []); ult = int(b, 16)
P = {}; out = []
def guarda(): json.dump(out, open("datos/estudios/rh_bot/sonda_vivo.json", "w"), indent=1)
while time.time() < FIN:
    b, _ = S.rpc("eth_blockNumber", [])
    if b:
        b = int(b, 16)
        if b > ult:
            L, e = S.rpc("eth_getLogs", [{"address": S.PM, "topics": [S.INIT], "fromBlock": hex(ult + 1), "toBlock": hex(b)}])
            for x in L or []:
                if x["topics"][2][-40:] != S.ETH[2:]: continue
                blk, _ = S.rpc("eth_getBlockByNumber", [x["blockNumber"], False])
                t = int(blk["timestamp"], 16)
                P[x["topics"][1]] = {"t0": t, "bloque": int(x["blockNumber"], 16), "hechas": []}
            ult = b
    now = time.time()
    for pid, p in P.items():
        for edad in (60, 300):
            if edad not in p["hechas"] and now - p["t0"] >= edad and now - p["t0"] < edad + 90:
                p["hechas"].append(edad)
                k = S.poolkey(pid, p["bloque"])
                if not k: continue
                t1 = time.time(); r = S.simular_ida_vuelta(k, 6 * 10 ** 15)
                r.update(pool=pid, token=k[1], edad=edad, edad_real=round(now - p["t0"]), seg_sim=round(time.time() - t1, 2),
                         granja=time.gmtime(p["t0"]).tm_min % 10 == 8, hooks=k[4], fee=k[2],
                         nacio=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(p["t0"])))
                out.append(r); print(json.dumps(r)[:300], flush=True); guarda()
    time.sleep(2)
guarda()
