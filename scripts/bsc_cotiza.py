"""30-dic (Fran: "¿por qué no te apoyas del bot?"): COTIZACIÓN EN PAPEL de nuestra propia compra y venta en BSC.
Solo simula con eth_simulateV1 / eth_call (no firma, no envía nada, sin llave). Billetera ficticia con saldo inventado.
- cot_compra(tok, wei): compra por PancakeSwap V2 (función con impuesto) -> tokens que recibiríamos de verdad.
- cot_venta(tok, tokens): vende esos tokens AHORA (saldo inyectado en el slot de balances) -> WBNB que cobraríamos.
Incluye impuestos, comisión y deslizamiento reales del momento. Devuelven (valor, None) o (None, motivo)."""
import json, time, urllib.request
ROUTER = "0x10ed43c718714eb63d5aa57b78b54704e256024e"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
YO = "0x00000000000000000000000000000000c0ffee30"       # ficticia
SIM = ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.defibit.io"]
SLOT = {}

# keccak-256 (Ethereum) en Python puro, para ubicar el saldo en el almacenamiento del token
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000, 0x000000000000808B, 0x0000000080000001,
       0x8000000080008081, 0x8000000000008009, 0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
       0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
       0x000000000000800A, 0x800000008000000A, 0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_R = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
M64 = (1 << 64) - 1
rot = lambda x, n: ((x << n) | (x >> (64 - n))) & M64 if n else x
def _f(A):
    for rc in _RC:
        C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]
        D = [C[x - 1] ^ rot(C[(x + 1) % 5], 1) for x in range(5)]
        A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
        B = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5): B[y][(2 * x + 3 * y) % 5] = rot(A[x][y], _R[x][y])
        A = [[B[x][y] ^ ((~B[(x + 1) % 5][y]) & B[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]
        A[0][0] ^= rc
    return A
def keccak(b):
    r = 136; b = bytearray(b) + b"\x01"
    while len(b) % r: b += b"\x00"
    b[-1] |= 0x80; A = [[0] * 5 for _ in range(5)]
    for o in range(0, len(b), r):
        for i in range(r // 8): A[i % 5][i // 5] ^= int.from_bytes(b[o + 8 * i:o + 8 * i + 8], "little")
        A = _f(A)
    return b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4))

P = lambda a: a.lower().replace("0x", "").rjust(64, "0")
U = lambda n: hex(n)[2:].rjust(64, "0")


def _rpc(m, p):
    err = None
    for i in range(4):
        try:
            q = urllib.request.Request(SIM[i % len(SIM)], data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=20))
            if "result" in r: return r["result"], None
            err = str(r.get("error"))[:80]
        except Exception as e: err = str(e)[:80]
        time.sleep(0.4 * (i + 1))
    return None, err


def _clave(slot, quien=YO, vyper=False):
    return "0x" + (keccak(bytes.fromhex(U(slot) + P(quien))) if vyper else keccak(bytes.fromhex(P(quien) + U(slot)))).hex()


def _slot(tok):
    """Slot del mapping de saldos: prueba 0..40 (Solidity y Vyper) con eth_call + override."""
    if tok in SLOT: return SLOT[tok]
    marca = 0x1234567890abcdef1234
    for s in range(41):
        for vy in (False, True):
            r, _ = _rpc("eth_call", [{"to": tok, "data": "0x70a08231" + P(YO)}, "latest", {tok: {"stateDiff": {_clave(s, vyper=vy): "0x" + U(marca)}}}])
            if r and len(r) >= 66 and int(r[:66], 16) == marca:
                SLOT[tok] = (s, vy); return SLOT[tok]
    SLOT[tok] = None; return None


def cot_compra(tok, wei):
    tok = tok.lower(); dl = int(time.time()) + 3600
    compra = "0xb6f9de95" + U(0) + U(0x80) + P(YO) + U(dl) + U(2) + P(WBNB) + P(tok)
    b = {"stateOverrides": {YO: {"balance": hex(wei + 10 ** 18)}},
         "calls": [{"from": YO, "to": ROUTER, "value": hex(wei), "data": compra},
                   {"from": YO, "to": tok, "data": "0x70a08231" + P(YO)}]}
    r, e = _rpc("eth_simulateV1", [{"blockStateCalls": [b], "validation": False}, "latest"])
    if r is None: return None, "sim_error:" + str(e)
    c = r[0]["calls"]
    if c[0]["status"] != "0x1": return None, "compra_falla:" + str(c[0].get("error", {}).get("message", ""))[:50]
    t = int(c[1]["returnData"], 16) if c[1].get("returnData", "0x") not in ("0x", "") else 0
    return (t, None) if t > 0 else (None, "compra_sin_tokens")


def cot_venta(tok, tokens):
    tok = tok.lower(); s = _slot(tok)
    if s is None: return None, "slot_saldo_no_hallado"
    dl = int(time.time()) + 3600
    aprueba = "0x095ea7b3" + P(ROUTER) + "f" * 64
    venta = "0x5c11d795" + U(tokens) + U(0) + U(0xa0) + P(YO) + U(dl) + U(2) + P(tok) + P(WBNB)
    b = {"stateOverrides": {YO: {"balance": hex(10 ** 18)}, tok: {"stateDiff": {_clave(s[0], vyper=s[1]): "0x" + U(tokens)}}},
         "calls": [{"from": YO, "to": tok, "data": aprueba},
                   {"from": YO, "to": ROUTER, "data": venta},
                   {"from": YO, "to": WBNB, "data": "0x70a08231" + P(YO)}]}
    r, e = _rpc("eth_simulateV1", [{"blockStateCalls": [b], "validation": False}, "latest"])
    if r is None: return None, "sim_error:" + str(e)
    c = r[0]["calls"]
    if c[1]["status"] != "0x1": return None, "VENTA_FALLA:" + str(c[1].get("error", {}).get("message", ""))[:50]
    w = int(c[2]["returnData"], 16) if c[2].get("returnData", "0x") not in ("0x", "") else 0
    return w, None


if __name__ == "__main__":
    assert keccak(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    import sys
    tok = sys.argv[1] if len(sys.argv) > 1 else "0x0e09fabb73bd3ade0a17ecc321fd13a19e81ce82"   # CAKE de prueba
    wei = 10 ** 16
    t, e = cot_compra(tok, wei); print("compra", t, e)
    if t:
        w, e = cot_venta(tok, t); print("venta", w, e, "ida y vuelta", round(w / wei, 4) if w else None, "slot", SLOT.get(tok.lower()))
