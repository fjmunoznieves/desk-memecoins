"""1-ene-2027 (lista 144 #135): por qué fallan las ventas simuladas del bot RH en papel (bot_sim = venta_falla, error
TRANSFER_FROM_FAILED). Solo lectura: eth_simulateV1 con dirección falsa y saldo simulado; no firma, no usa llaves.
Para cada token con venta_falla y un control con bot_sim ok cercano en el tiempo, HOY (el RPC público no guarda estado histórico) y, de la cadena, las ventas de la 1.ª hora:
  A) compra + transfer() simple a otra dirección         -> ¿el token deja mover lo comprado?
  B) compra + approve(otra) + transferFrom() por la otra  -> ¿transferFrom funciona fuera de Permit2?
  C) compra + approve Permit2 + permit + venta (igual que el bot) -> reproduce la falla
  D) ventas de terceros en la 1.ª hora tras la señal (Swap del pool con token entrando) y billeteras distintas que vendieron.
Salida: datos/estudios/rh_bot/venta_falla_diag.json y venta_falla_diag.txt"""
import csv, json, sys, time, calendar, collections
sys.path.insert(0, "scripts"); import rh_swap as RS
from eth_abi import encode

SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
OTRA = "0x000000000000000000000000000000000000beef"
F = list(csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t"))
MAL = [f for f in F if f.get("bot_sim") == "venta_falla"]
OK = [f for f in F if f.get("bot_sim") == "ok"]
ts = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
CTRL = []
for m in MAL:
    c = min((o for o in OK if o not in CTRL), key=lambda o: abs(ts(o["t_senal_utc"]) - ts(m["t_senal_utc"])), default=None)
    if c: CTRL.append(c)
lat = int(RS.rpc("eth_blockNumber", [])[0], 16)
BT = {}
def bts(b):
    if b not in BT:
        r, _ = RS.rpc("eth_getBlockByNumber", [hex(b), False]); BT[b] = int(r["timestamp"], 16)
    return BT[b]
def bloque(t):
    lo, hi = lat - 60_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < t: lo = mid
        else: hi = mid
    return hi
def s_(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v

def sim(calls, blk):
    # 1-ene: el RPC público de RH NO guarda estado histórico ("historical state ... not available"): se simula en 'latest'
    r, e = RS.rpc("eth_simulateV1", [{"blockStateCalls": [{"stateOverrides": {RS.FALSO: {"balance": hex(10 ** 20)}}, "calls": calls}],
                                       "traceTransfers": True, "validation": False}, "latest"])
    if e or not r: return None, str(e)[:160]
    return r[0]["calls"], None

def uno(f, grupo):
    o = dict(grupo=grupo, t=f["t_senal_utc"], tok=f["contrato"], motivo=f["motivo"], usd20=f["usd20"], bot_sim=f["bot_sim"])
    try:
        b = bloque(ts(f["t_senal_utc"])); o["bloque"] = b
        L, _ = RS.rpc("eth_getLogs", [{"address": RS.PM, "topics": [RS.INIT, f["pool"]], "fromBlock": hex(b - 40000), "toBlock": hex(b + 10)}])
        k = None
        if L:
            x = L[0]; d = x["data"][2:]; tsp = int(d[64:128], 16); tsp = tsp - (1 << 256) if tsp >> 255 else tsp
            k = ("0x" + x["topics"][2][-40:], "0x" + x["topics"][3][-40:], int(d[0:64], 16), tsp, "0x" + d[128 + 24:192])
        if not k: o["err"] = "sin_key"; return o
        tok = k[1]
        # D) ventas de terceros 1.ª hora (token entra al pool: amount0 > 0 desde el pool = el que vende recibe ETH)
        V = []; s = b
        while s <= b + 36000:
            e2 = min(b + 36000, s + 4999)
            Lg, _ = RS.rpc("eth_getLogs", [{"address": RS.PM, "topics": [SWAP, f["pool"]], "fromBlock": hex(s), "toBlock": hex(e2)}])
            V += [x for x in (Lg or []) if s_(x["data"][2:66]) > 0]; s = e2 + 1
        quien = set()
        for x in V[:40]:
            t, _ = RS.rpc("eth_getTransactionByHash", [x["transactionHash"]])
            if t: quien.add(t["from"].lower())
        o["D_ventas_1h"] = len(V); o["D_vendedores_distintos_(40 prim.)"] = len(quien)
        to, val, data = RS.orden_compra(k, 6 * 10 ** 15)
        cs, e = sim([{"from": RS.FALSO, "to": to, "value": hex(val), "data": data}], 0)
        if e or cs[0].get("status") != "0x1":
            o["compra_hoy"] = "falla " + str(e or cs[0].get("error"))[:100]; print(o, flush=True); return o
        n = RS._recibido(cs[0].get("logs"), tok); o["tokens"] = n
        compra = {"from": RS.FALSO, "to": to, "value": hex(val), "data": data}
        tr = "0xa9059cbb" + encode(["address", "uint256"], [OTRA, n]).hex()
        cs, e = sim([compra, {"from": RS.FALSO, "to": tok, "data": tr}], 0)
        o["A_transfer"] = "ok" if cs and cs[1].get("status") == "0x1" else "falla " + str(e or (cs[1].get("error") if cs else ""))[:100]
        ap = "0x095ea7b3" + encode(["address", "uint256"], [OTRA, n]).hex()
        tf = "0x23b872dd" + encode(["address", "address", "uint256"], [RS.FALSO, OTRA, n]).hex()
        cs, e = sim([compra, {"from": RS.FALSO, "to": tok, "data": ap}, {"from": OTRA, "to": tok, "data": tf}], 0)
        o["B_transferFrom"] = "ok" if cs and cs[2].get("status") == "0x1" else "falla " + str(e or (cs[2].get("error") if cs else ""))[:100]
        r = RS.simular_ida_vuelta(k, 6 * 10 ** 15)
        o["C_venta_bot"] = r.get("estado") + (" " + str(r.get("detalle"))[:80] if r.get("detalle") else "")
    except Exception as ex:
        o["err"] = str(ex)[:120]
    print(o, flush=True); return o

OUT = [uno(f, "venta_falla") for f in MAL] + [uno(f, "control_ok") for f in CTRL]
json.dump(OUT, open("datos/estudios/rh_bot/venta_falla_diag.json", "w"), indent=1)
L2 = [f"Diagnóstico ventas fallidas bot RH papel | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | simulación en estado ACTUAL (RPC sin histórico); ventas 1.ª h leídas de la cadena (medido)"]
for g in ("venta_falla", "control_ok"):
    G = [o for o in OUT if o["grupo"] == g]
    c = lambda k: collections.Counter((o.get(k) or o.get("err") or ("compra_hoy_falla" if o.get("compra_hoy") else "-")).split(" ")[0] for o in G)
    L2.append(f"{g}: n {len(G)} | A transfer {dict(c('A_transfer'))} | B transferFrom {dict(c('B_transferFrom'))} | C venta bot {dict(c('C_venta_bot'))}")
    L2.append(f"   ventas de terceros 1.ª h: tokens con >=1 venta {sum(1 for o in G if (o.get('D_ventas_1h') or 0) > 0)}/{len(G)} | "
              f"mediana vendedores distintos {sorted(o.get('D_vendedores_distintos_(40 prim.)', 0) for o in G)[len(G) // 2] if G else 0} | "
              f"papel usd20 {sum(float(o['usd20'] or 0) for o in G):+.1f} (tp {sum(o['motivo'] == 'tp' for o in G)}, rug {sum(o['motivo'] == 'rug' for o in G)})")
open("datos/estudios/rh_bot/venta_falla_diag.txt", "w").write("\n".join(L2) + "\n"); print("\n".join(L2))
