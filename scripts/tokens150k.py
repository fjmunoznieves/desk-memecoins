"""Tokens vistos por los escaneos 8-21 dic que pasaron 150.000 de MC (datos/estudios/t150/lista.tsv): revisa en la red
si son trampa y si se pueden modificar. Solo lectura, no envía nada.
EVM (BSC, Robinhood): marcas de congelar/bloquear en el código, proxy actualizable (EIP-1967/beacon), dueño activo,
 y en BSC venta simulada (eth_simulateV1: compra 0,03 BNB por PancakeSwap V2, aprueba y vende la mitad 3 min después).
Solana: mintAuthority, freezeAuthority, metadatos modificables, extensiones Token-2022 peligrosas.
Además MC actual en DexScreener. Salida: datos/estudios/t150/resultado.tsv"""
import csv, json, re, time, urllib.request, concurrent.futures as cf

UA = {"Content-Type": "application/json", "User-Agent": "desk-scan"}
RPC = {"bsc": ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.defibit.io", "https://bsc-dataseed1.ninicoin.io"],
       "robinhood": ["https://rpc.mainnet.chain.robinhood.com"],
       "solana": ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]}


def post(u, body, timeout=30):
    req = urllib.request.Request(u, data=json.dumps(body).encode(), headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)


def rpc(ch, m, p):
    for intento in range(3):
        for u in RPC[ch]:
            try:
                j = post(u, {"jsonrpc": "2.0", "id": 1, "method": m, "params": p})
                if "result" in j: return j["result"]
                if "error" in j and m in ("eth_call", "eth_simulateV1"): return {"_error": j["error"]}
            except Exception: continue
        time.sleep(1 + intento)
    return None


# ---------------- EVM ----------------
MARCAS = {"congela": b"Token is frozen", "bloquea_dex": b"Blocked DEX", "sel_16503bfe": bytes.fromhex("6316503bfe")}
PALABRAS = (b"frozen", b"freeze", b"blacklist", b"blocked", b"not allowed", b"whitelist", b"paused", b"antibot", b"cooldown")
ROUTER = "0x10ed43c718714eb63d5aa57b78b54704e256024e"; WBNB = "bb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
USDT = "55d398326f99059ff775485246999027b3197955"
P = lambda a: a.lower().replace("0x", "").rjust(64, "0"); U = lambda n: hex(n)[2:].rjust(64, "0")
YO = "0x00000000000000000000000000000000c0ffee15"


def venta_bsc(tok):
    wei = 3 * 10 ** 16
    for ruta in ([WBNB, tok[2:].lower()], [WBNB, USDT, tok[2:].lower()]):
        rc = "".join(P(a) for a in ruta)
        q = rpc("bsc", "eth_call", [{"to": ROUTER, "data": "0xd06ca61f" + U(wei) + U(0x40) + U(len(ruta)) + rc}, "latest"])
        if not isinstance(q, str) or len(q) < 66: continue
        esperado = int(q[-64:], 16)
        if esperado == 0: continue
        dl = int(time.time()) + 3600; rv = "".join(P(a) for a in reversed(ruta))
        compra = "0xb6f9de95" + U(0) + U(0x80) + P(YO) + U(dl) + U(len(ruta)) + rc
        aprueba = "0x095ea7b3" + P(ROUTER) + "f" * 64
        venta = "0x791ac947" + U(esperado // 2) + U(0) + U(0xa0) + P(YO) + U(dl) + U(len(ruta)) + rv
        b1 = {"stateOverrides": {YO: {"balance": hex(10 ** 18)}},
              "calls": [{"from": YO, "to": ROUTER, "value": hex(wei), "data": compra}, {"from": YO, "to": tok.lower(), "data": aprueba}]}
        b2 = {"blockOverrides": {"time": hex(int(time.time()) + 180)}, "calls": [{"from": YO, "to": ROUTER, "data": venta}]}
        r = rpc("bsc", "eth_simulateV1", [{"blockStateCalls": [b1, b2], "validation": False}, "latest"])
        if not isinstance(r, list): return "no_simulable"
        c1, c2 = r[0]["calls"], r[1]["calls"][0]
        if c1[0]["status"] != "0x1": return "compra_falla"
        if c2["status"] == "0x1": return "vende_ok"
        msg = str(c2.get("error", {}).get("message", ""))
        if "INSUFFICIENT" in msg or "PancakeLibrary" in msg or "Pancake: INSU" in msg: return "pool_sin_liquidez"
        return "VENTA_FALLA:" + msg[:50].replace("\t", " ")
    return "sin_par_v2"


def evm(ch, t):
    c = rpc(ch, "eth_getCode", [t, "latest"])
    if c is None: return {"estado_red": "sin_respuesta"}
    m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", c)
    if m: c = rpc(ch, "eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
    b = bytes.fromhex(c[2:]) if len(c) > 2 else b""
    imp = rpc(ch, "eth_getStorageAt", [t, "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "latest"]) or "0x0"
    bea = rpc(ch, "eth_getStorageAt", [t, "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50", "latest"]) or "0x0"
    o = rpc(ch, "eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
    if not isinstance(o, str) or len(o) < 66: dueno = "sin_funcion"
    else: dueno = "renunciado" if int(o[-40:], 16) in (0, 0xdead, 0x000000000000000000000000000000000000dEaD) else "activo"
    d = {"estado_red": "ok" if b else "sin_codigo", "bytes": len(b),
         "trampa_codigo": ",".join(k for k, v in MARCAS.items() if v in b) or "-",
         "palabras": ",".join(p.decode() for p in PALABRAS if p in b.lower()) or "-",
         "actualizable": "si" if int(imp, 16) or int(bea, 16) else "no", "dueno": dueno, "venta_sim": "no_probada"}
    try:   # 21-dic: oferta para calcular MC en estudios 180 d (precio de vela x oferta)
        ts_ = rpc(ch, "eth_call", [{"to": t, "data": "0x18160ddd"}, "latest"]); de = rpc(ch, "eth_call", [{"to": t, "data": "0x313ce567"}, "latest"])
        d["oferta"] = int(ts_, 16) / 10 ** int(de, 16) if isinstance(ts_, str) and isinstance(de, str) and len(ts_) > 2 and len(de) > 2 else ""
    except Exception: d["oferta"] = ""
    if ch == "bsc" and b:
        try: d["venta_sim"] = venta_bsc(t)
        except Exception as e: d["venta_sim"] = "error_sim"
    return d


# ---------------- Solana ----------------
def solana(mints):
    from solders.pubkey import Pubkey
    META = Pubkey.from_string("metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bgBN8x1s")
    out = {}
    def valida(m):
        try: Pubkey.from_string(m); return True
        except Exception: return False
    for m in [m for m in mints if not valida(m)]: out[m] = {"estado_red": "direccion_invalida"}
    mints = [m for m in mints if valida(m)]
    for i in range(0, len(mints), 100):
        lote = mints[i:i + 100]
        r = rpc("solana", "getMultipleAccounts", [lote, {"encoding": "jsonParsed"}])
        pdas = []
        for m in lote:
            try: pdas.append(str(Pubkey.find_program_address([b"metadata", bytes(META), bytes(Pubkey.from_string(m))], META)[0]))
            except Exception: pdas.append("11111111111111111111111111111111")
        rm = rpc("solana", "getMultipleAccounts", [pdas, {"encoding": "base64"}])
        vals = (r or {}).get("value") or [None] * len(lote); mvals = (rm or {}).get("value") or [None] * len(lote)
        for m, a, ma in zip(lote, vals, mvals):
            if not a: out[m] = {"estado_red": "sin_cuenta"}; continue
            info = (a.get("data") or {}).get("parsed", {}).get("info", {}) if isinstance(a.get("data"), dict) else {}
            prog = "token2022" if a.get("owner") == "TokenzQdBNbLqP5VEhdkAbS1nHkdFHpQXmuZBX2B8Ln" else "spl"
            ext = [e.get("extension") for e in info.get("extensions", [])]
            mala = [e for e in ext if e in ("transferHook", "permanentDelegate", "transferFeeConfig", "nonTransferable",
                                             "defaultAccountState", "pausableConfig", "confidentialTransferMint")]
            meta = "sin_metaplex"
            for e in info.get("extensions", []):
                if e.get("extension") == "tokenMetadata":
                    meta = "modificable" if e.get("state", {}).get("updateAuthority") else "fija"
            if ma and ma.get("data"):
                import base64
                raw = base64.b64decode(ma["data"][0])
                try:
                    k = 1 + 32 + 32
                    for _ in range(3):
                        n = int.from_bytes(raw[k:k + 4], "little"); k += 4 + n
                    k += 2
                    if raw[k] == 1: k += 1 + 4 + int.from_bytes(raw[k + 1:k + 5], "little") * 34
                    else: k += 1
                    k += 1
                    meta = "modificable" if raw[k] == 1 else "fija"
                except Exception: meta = "no_leida"
            out[m] = {"estado_red": "ok", "programa": prog, "mint_auth": "si" if info.get("mintAuthority") else "no",
                      "freeze_auth": "si" if info.get("freezeAuthority") else "no", "metadatos": meta,
                      "ext_peligrosas": ",".join(mala) or "-"}
        time.sleep(0.4)
    return out


# ---------------- DexScreener ----------------
def dex(ch, toks):
    out = {}
    for i in range(0, len(toks), 30):
        lote = toks[i:i + 30]
        for intento in range(3):
            try:
                req = urllib.request.Request(f"https://api.dexscreener.com/tokens/v1/{ch}/" + ",".join(lote), headers={"User-Agent": "desk-scan"})
                with urllib.request.urlopen(req, timeout=30) as r: pares = json.load(r)
                break
            except Exception: pares = None; time.sleep(3)
        for p in pares or []:
            t = (p.get("baseToken") or {}).get("address", "")
            key = t if ch == "solana" else t.lower()
            liq = (p.get("liquidity") or {}).get("usd") or 0
            if key not in out or liq > out[key][1]:
                out[key] = (p.get("marketCap") or p.get("fdv") or 0, liq)
        time.sleep(0.25)
    return out


import os
LISTA = os.environ.get("LISTA", "datos/estudios/t150/lista.tsv"); SALIDA = os.environ.get("SALIDA", "datos/estudios/t150/resultado.tsv")
filas = list(csv.DictReader(open(LISTA), delimiter="\t"))
print({c: sum(1 for f in filas if f["cadena"] == c) for c in ("bsc", "robinhood", "solana")}, flush=True)
res = {}
for ch in ("bsc", "robinhood"):
    toks = [f["token"] for f in filas if f["cadena"] == ch]
    t0 = time.time()
    with cf.ThreadPoolExecutor(6) as ex:
        for t, d in zip(toks, ex.map(lambda t: evm(ch, t), toks)): res[(ch, t)] = d
    print(ch, "red", len(toks), f"{time.time() - t0:.0f} s", flush=True)
try:
    sol = solana([f["token"] for f in filas if f["cadena"] == "solana"])
    for m, d in sol.items(): res[("solana", m)] = d
except Exception as e: print("solana error", e)
print("solana red", sum(1 for k in res if k[0] == "solana"), flush=True)
dx = {}
for ch in ("bsc", "robinhood", "solana"):
    dx[ch] = dex(ch, [f["token"] for f in filas if f["cadena"] == ch])
    print(ch, "dexscreener", len(dx[ch]), flush=True)

COLS = ["estado_red", "bytes", "trampa_codigo", "palabras", "actualizable", "dueno", "venta_sim",
        "programa", "mint_auth", "freeze_auth", "metadatos", "ext_peligrosas", "oferta"]
o = open(SALIDA, "w")
o.write("\t".join(list(filas[0].keys()) + COLS + ["mc_actual", "liq_actual", "clase"]) + "\n")
for f in filas:
    ch, t = f["cadena"], f["token"]; d = res.get((ch, t), {"estado_red": "sin_respuesta"})
    mc, liq = dx[ch].get(t if ch == "solana" else t.lower(), ("", ""))
    if d.get("estado_red") != "ok": clase = "sin_datos_red"
    elif ch == "solana":
        if d["freeze_auth"] == "si" or d["ext_peligrosas"] != "-": clase = "trampa_posible"
        elif d["mint_auth"] == "si" or d["metadatos"] == "modificable": clase = "modificable"
        else: clase = "limpio_no_modificable"
    else:
        if d["trampa_codigo"] != "-" or d["venta_sim"].startswith("VENTA_FALLA"): clase = "trampa"
        elif d["actualizable"] == "si" or d["dueno"] == "activo": clase = "modificable"
        elif ch == "bsc" and d["venta_sim"] != "vende_ok": clase = "limpio_no_modificable_venta_sin_probar"
        else: clase = "limpio_no_modificable"
    o.write("\t".join([f[k] for k in filas[0].keys()] + [str(d.get(c, "")) for c in COLS] +
                      [str(round(mc)) if mc != "" else "", str(round(liq)) if liq != "" else "", clase]) + "\n")
o.close()
from collections import Counter
rs = list(csv.DictReader(open(SALIDA), delimiter="\t"))
for ch in ("bsc", "robinhood", "solana"):
    x = [r for r in rs if r["cadena"] == ch]
    print(ch, len(x), Counter(r["clase"] for r in x).most_common())
    if ch != "solana": print("  venta_sim", Counter(r["venta_sim"][:20] for r in x).most_common(8), "dueno", Counter(r["dueno"] for r in x))
    else: print("  mint", Counter(r["mint_auth"] for r in x), "freeze", Counter(r["freeze_auth"] for r in x), "meta", Counter(r["metadatos"] for r in x), "ext", Counter(r["ext_peligrosas"] for r in x).most_common(5))
