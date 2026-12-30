"""Compra/venta Uniswap v4 en Robinhood (27-dic, Fran pidió bot RH granja). AQUÍ SOLO PAPEL: arma la orden igual que la
real (Universal Router execute, V4_SWAP 0x10, acciones SWAP_EXACT_IN_SINGLE/SETTLE_ALL/TAKE_ALL, formato verificado en
la cadena con datos/estudios/rh_bot/sonda_router.json) y la SIMULA con eth_simulateV1 desde una dirección falsa con
saldo simulado. No firma, no usa llaves, no gasta nada."""
import json, time, urllib.request
from eth_abi import encode

U = "https://rpc.mainnet.chain.robinhood.com"
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
ROUTER = "0x8876789976decbfcbbbe364623c63652db8c0904"
PERMIT2 = "0x000000000022D473030F116dDEE9F6B43aC78BA3"
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
ETH = "0x0000000000000000000000000000000000000000"
FALSO = "0x000000000000000000000000000000000d35c0de"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ETH_LOG = "0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"   # traceTransfers marca así las transferencias de ETH nativo
MAX160 = (1 << 160) - 1


def rpc(m, p):
    for i in range(4):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=30))
            return r.get("result"), r.get("error")
        except Exception as e:
            err = {"red": str(e)[:80]}; time.sleep(1 + i)
    return None, err


def poolkey(pool_id, desde=0):
    """PoolKey (c0, c1, fee, tickSpacing, hooks) leyendo el evento Initialize del pool."""
    L, e = rpc("eth_getLogs", [{"address": PM, "topics": [INIT, pool_id], "fromBlock": hex(desde), "toBlock": "latest"}])
    if not L: return None
    x = L[0]; d = x["data"][2:]
    c0 = "0x" + x["topics"][2][-40:]; c1 = "0x" + x["topics"][3][-40:]
    fee = int(d[0:64], 16); ts = int(d[64:128], 16)
    if ts >> 255: ts -= 1 << 256
    hooks = "0x" + d[128 + 24:192]
    return (c0, c1, fee, ts, hooks)


def _execute(key, zero_for_one, amt_in, min_out, deadline):
    c_in, c_out = (key[0], key[1]) if zero_for_one else (key[1], key[0])
    p0 = encode(["((address,address,uint24,int24,address),bool,uint128,uint128,bytes)"],
                [((key[0], key[1], key[2], key[3], key[4]), zero_for_one, amt_in, min_out, b"")])
    p1 = encode(["address", "uint256"], [c_in, amt_in])
    p2 = encode(["address", "uint256"], [c_out, min_out])
    v4 = encode(["bytes", "bytes[]"], [bytes([0x06, 0x0c, 0x0f]), [p0, p1, p2]])
    return "0x3593564c" + encode(["bytes", "bytes[]", "uint256"], [bytes([0x10]), [v4], deadline]).hex()


def orden_compra(key, eth_wei, min_tokens=0, deadline=None):
    """ETH nativo -> token. Devuelve (to, value, data) listo para firmar (en papel solo se simula)."""
    assert key[0] == ETH, "solo pools contra ETH nativo"
    return ROUTER, eth_wei, _execute(key, True, eth_wei, min_tokens, deadline or int(time.time()) + 120)


def orden_venta(key, tokens, min_eth=0, deadline=None):
    assert key[0] == ETH
    return ROUTER, 0, _execute(key, False, tokens, min_eth, deadline or int(time.time()) + 120)


def _sim(calls, saldo_eth=10 ** 20, bloque="latest"):
    blk = {"stateOverrides": {FALSO: {"balance": hex(saldo_eth)}}, "calls": calls}
    return rpc("eth_simulateV1", [{"blockStateCalls": [blk], "traceTransfers": True, "validation": False}, bloque])


def _recibido(logs, token, a=FALSO):
    t = 0
    for l in logs or []:
        if l["address"].lower() == token.lower() and l["topics"][0] == TRANSFER and l["topics"][2][-40:] == a[2:].lower():
            t += int(l["data"], 16)
    return t


def simular_ida_vuelta(key, eth_wei, bloque="latest"):
    """Compra eth_wei y vende todo lo comprado en el mismo bloque simulado. Devuelve dict con tokens, eth de vuelta y estado."""
    tok = key[1]
    to, val, data = orden_compra(key, eth_wei)
    r, e = _sim([{"from": FALSO, "to": to, "value": hex(val), "data": data}], bloque=bloque)
    if e or not r: return {"estado": "sim_error", "detalle": str(e)[:120]}
    c = r[0]["calls"][0]
    if c.get("status") != "0x1": return {"estado": "compra_falla", "detalle": str(c.get("error"))[:120]}
    tokens = _recibido(c.get("logs"), tok)
    if not tokens: return {"estado": "compra_sin_tokens"}
    to2, _, data2 = orden_venta(key, tokens)
    ap = "0x095ea7b3" + encode(["address", "uint256"], [PERMIT2, (1 << 256) - 1]).hex()
    p2 = "0x87517c45" + encode(["address", "address", "uint160", "uint48"], [tok, ROUTER, MAX160, int(time.time()) + 3600]).hex()
    r, e = _sim([{"from": FALSO, "to": to, "value": hex(val), "data": data},
                 {"from": FALSO, "to": tok, "data": ap},
                 {"from": FALSO, "to": PERMIT2, "data": p2},
                 {"from": FALSO, "to": to2, "data": data2}], bloque=bloque)
    if e or not r: return {"estado": "sim_error", "tokens": tokens, "detalle": str(e)[:120]}
    cs = r[0]["calls"]
    if any(x.get("status") != "0x1" for x in cs):
        i = next(i for i, x in enumerate(cs) if x.get("status") != "0x1")
        return {"estado": ["compra", "approve", "permit2", "venta"][i] + "_falla", "tokens": tokens, "detalle": str(cs[i].get("error"))[:120]}
    vuelta = _recibido(cs[3].get("logs"), ETH_LOG)
    gas = sum(int(x.get("gasUsed", "0x0"), 16) for x in cs)
    return {"estado": "ok", "tokens": tokens, "eth_vuelta": vuelta, "ida_vuelta": vuelta / eth_wei if eth_wei else 0, "gas": gas}


def simular_venta_bloque_siguiente(key, eth_wei, tokens, bloque="latest"):
    """30-dic: igual que simular_ida_vuelta pero la venta va en el BLOQUE SIGUIENTE simulado (para descartar que la falla
    sea una regla 'no vender en el mismo bloque de la compra'). Solo simulación, dirección falsa, no firma ni gasta."""
    tok = key[1]
    to, val, data = orden_compra(key, eth_wei)
    to2, _, data2 = orden_venta(key, tokens)
    ap = "0x095ea7b3" + encode(["address", "uint256"], [PERMIT2, (1 << 256) - 1]).hex()
    p2 = "0x87517c45" + encode(["address", "address", "uint160", "uint48"], [tok, ROUTER, MAX160, int(time.time()) + 3600]).hex()
    b1 = {"stateOverrides": {FALSO: {"balance": hex(10 ** 20)}}, "calls": [
        {"from": FALSO, "to": to, "value": hex(val), "data": data}, {"from": FALSO, "to": tok, "data": ap}, {"from": FALSO, "to": PERMIT2, "data": p2}]}
    b2 = {"calls": [{"from": FALSO, "to": to2, "data": data2}]}
    r, e = rpc("eth_simulateV1", [{"blockStateCalls": [b1, b2], "traceTransfers": True, "validation": False}, bloque])
    if e or not r or len(r) < 2: return {"estado": "sim_error", "detalle": str(e)[:120]}
    if any(x.get("status") != "0x1" for x in r[0]["calls"]): return {"estado": "compra_falla"}
    c = r[1]["calls"][0]
    if c.get("status") != "0x1": return {"estado": "venta_falla", "detalle": str(c.get("error"))[:120]}
    v = _recibido(c.get("logs"), ETH_LOG)
    return {"estado": "ok", "ida_vuelta": v / eth_wei if eth_wei else 0}
