"""Base BSC 180 d en cadena (23-dic, mismo método que rh_base.py; solo lectura, papel).
Para cada token de la muestra bsc180 (pares de DexScreener, al azar por día) baja los eventos de su par
desde que nace hasta +24 h: v2 Sync/Mint/Burn o v3 Swap/Mint/Burn (PancakeSwap). Guarda crudo compacto:
  ev: [bloque, tipo, d0, d1, d2]  tipo S=Sync(r0,r1) W=v3 Swap(a0,a1,sqrtP) M/B = Mint/Burn (v2: a0,a1; v3: monto L)
  t0 bloque/tiempo de inicio y fin para pasar bloque -> hora. Salida datos/estudios/bsc180/base_out_XX.jsonl.gz"""
import json, gzip, os, time, urllib.request
D = "datos/estudios/bsc180"; FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
URLS = ["https://bsc-mainnet.nodereal.io/v1/64a9df0874fb4a93b9d0a3849de012d3"]   # endpoint público gratis (sin cuenta), da historial hasta 10.000 bloques por consulta (sonda 23-dic)
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
MINT2 = "0x4c209b5fc8ad50758f13e2e1088ba56a560dff690a1c6fef26394f4c03821c4f"
BURN2 = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
SW3P = "0x19b47279256b2a23a1665c810c8d55a1758940ee09377d4f8d26497a3577dc83"
SW3U = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"
MINT3 = "0x7a53080ba414158be7ec69b987b5fb7d07dee101fe85488f0853ae16239d0bde"
BURN3 = "0x0c396cd989a39f4459b5fa1aed6a9a8dcdbc45908acfd67e028cd568da98982c"
TIPO = {SYNC: "S", MINT2: "M", BURN2: "B", SW3P: "W", SW3U: "W", MINT3: "M", BURN3: "B"}
ui = 0
DBG = os.environ.get("DBG") == "1"
def rpc(m, p):
    global ui
    malos = 0
    for i in range(8):
        U = URLS[(ui + i) % len(URLS)]
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: ui = (ui + i) % len(URLS); return r["result"]
            if m == "eth_getLogs": malos += 1
            if DBG: print("rpc", U, m, str(r.get("error"))[:120], flush=True)
            if malos >= 2: return None             # dos servidores dicen error -> partir rango
        except Exception as e:
            if DBG: print("exc", U, m, str(e)[:120], flush=True)
            time.sleep(1 + i)
    return None
def logs(f, a, b):
    out = []; pila = [(x, min(x + 9999, b)) for x in range(a, b + 1, 10000)][::-1]
    while pila:
        x, y = pila.pop()
        r = rpc("eth_getLogs", [dict(f, fromBlock=hex(x), toBlock=hex(y))])
        if r is None:
            if y - x > 500: m = (x + y) // 2; pila += [(x, m), (m + 1, y)]; continue
            return None
        out += r
    return out
BT = {}
def bts(b):
    if b not in BT:
        r = rpc("eth_getBlockByNumber", [hex(b), False]); BT[b] = int(r["timestamp"], 16) if r else None
    return BT[b]
LAST = int(rpc("eth_blockNumber", []), 16); LT = bts(LAST)
def bloque(t):
    lo, hi = 1, LAST
    b = int(LAST - (LT - t) / 0.75)        # estimación y búsqueda
    for _ in range(40):
        b = max(lo, min(hi, b)); tb = bts(b)
        if tb is None: return None
        if abs(tb - t) <= 2: return b
        if tb < t: lo = b + 1
        else: hi = b - 1
        if lo > hi: return b
        tl, th = bts(lo), bts(hi)
        b = lo + int((t - tl) / max(1e-9, (th - tl)) * (hi - lo)) if th and tl and th > tl else (lo + hi) // 2
    return b
def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1))
M = json.load(open(f"{D}/muestra.json")); E = sorted(M.items())[SH::NS]
OUT = f"{D}/base_out_{SH:02d}.jsonl.gz"; hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError): pass
f = gzip.open(OUT, "at"); n = 0; err = 0
for tok, v in E:
    if time.time() > FIN: break
    if tok in hecho: continue
    p = v["par"]; t = v["t"]
    t0 = rpc("eth_call", [{"to": p, "data": "0x0dfe1681"}, "latest"])
    es0 = bool(t0) and ("0x" + t0[-40:]).lower() == tok.lower()
    b0 = bloque(t - 120); b1 = bloque(t + 86400) if t + 86400 < LT else LAST
    if not b0 or not b1: err += 1; print("sin bloque", tok, b0, b1, flush=True); continue
    L = logs({"address": p}, b0, b1)
    if L is None: err += 1; print("sin logs", tok, b0, b1, flush=True); continue
    ev = []
    for x in L:
        tp = TIPO.get(x["topics"][0] if x["topics"] else "")
        if not tp: continue
        d = x["data"][2:]; w = [d[i:i + 64] for i in range(0, len(d), 64)]
        if tp == "S": ev.append([int(x["blockNumber"], 16), "S", int(w[0], 16), int(w[1], 16)])
        elif tp == "W": ev.append([int(x["blockNumber"], 16), "W", s(w[0]), s(w[1]), int(w[2], 16)])
        elif len(x["topics"]) >= 4: ev.append([int(x["blockNumber"], 16), tp, int(w[1] if tp == "M" else w[0], 16)])  # v3: monto L
        else: ev.append([int(x["blockNumber"], 16), tp, int(w[0], 16), int(w[1], 16)])
    f.write(json.dumps(dict(tok=tok, par=p, t=t, es0=es0, b0=b0, tb0=bts(b0), b1=b1, tb1=bts(b1), ev=ev)) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n, "errores", err, "de", len(E))
