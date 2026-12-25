"""BSC COMPLETO por tramos de 30 días (24-dic, Fran: "datos reales, nada de estimación"; idea Fran de a 30 días).
TODOS los pares PancakeSwap V2 contra WBNB creados en [T0, T1) (no muestra). Fases:
  lista  = eventos PairCreated de la fábrica en el tramo (RPC públicos).
  precio = por par (shard i % NS): supply real (totalSupply/decimals, eth_call) + velas de 1 h del MISMO par en GeckoTerminal, 7 días.
MC = precio USD × supply real. Solo lectura, sin claves."""
import json, gzip, os, time, urllib.request, collections, sys
sys.path.insert(0, os.path.dirname(__file__)); from gt_comun import velas_hora
T1 = int(os.environ.get("T1", 1798106400)); T0 = int(os.environ.get("T0", 1795514400)); TR = os.environ.get("TRAMO", "d000_030")
D = f"datos/estudios/bsc_todo30/{TR}"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
FAB = "0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73"; TOPIC = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
RPCS = ["https://bsc-mainnet.nodereal.io/v1/64a9df0874fb4a93b9d0a3849de012d3", "https://bsc-rpc.publicnode.com", "https://bsc.drpc.org", "https://binance.llamarpc.com", "https://rpc.ankr.com/bsc", "https://bsc-dataseed.bnbchain.org"]
RPCU = os.environ.get("BSC_RPC_URL", "").strip()   # 25-dic: Infura gratis (Fran), getLogs hasta 5000 bloques, 30 d atrás OK
if RPCU and not RPCU.startswith("http"): RPCU = "https://" + RPCU
if RPCU: RPCS.insert(0, RPCU)
malos = collections.Counter()
def rpc(m, params, tries=8):
    for i in range(tries):
        u = sorted(RPCS, key=lambda u: malos[u])[i % len(RPCS)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
            malos[u] += 1
            if malos[u] <= 3: print("rpc error", u, m, str(r.get("error"))[:200], flush=True)
        except Exception as e:
            if "429" in str(e) and "nodereal" in u:
                time.sleep(min(90, 10 * (i + 1))); continue   # gratis sin cuenta: esperar, no castigar
            malos[u] += 1
            if malos[u] <= 3: print("rpc fallo", u, m, str(e)[:150], flush=True)
        time.sleep(1 + i)
    return None
ESK = "" if RPCU else os.environ.get("ETHERSCAN_KEY", "")   # Etherscan gratis no cubre BSC
def es_logs(a, b):
    """Etherscan v2 (chainid 56) getLogs, paginado de a 1000; None si falla."""
    out = []
    for page in range(1, 11):
        u = (f"https://api.etherscan.io/v2/api?chainid=56&module=logs&action=getLogs&address={FAB}&topic0={TOPIC}"
             f"&fromBlock={a}&toBlock={b}&page={page}&offset=1000&apikey={ESK}")
        for i in range(5):
            try:
                j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio"}), timeout=40)); break
            except Exception as e: j = None; time.sleep(2 + 2 * i)
        time.sleep(0.25)
        if j is None: return None
        if j.get("status") != "1":
            if "No records" in str(j.get("message")): return out
            print("etherscan", str(j.get("message"))[:80], str(j.get("result"))[:160], flush=True); return None
        out += j["result"]
        if len(j["result"]) < 1000: return out
    return out if len(out) < 10000 else None   # demasiados: que parta el rango
def es_bloque(t, cual):
    """Etherscan v2: bloque por fecha (sin RPC). None si falla."""
    u = f"https://api.etherscan.io/v2/api?chainid=56&module=block&action=getblocknobytime&timestamp={t}&closest={cual}&apikey={ESK}"
    for i in range(5):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio"}), timeout=40))
            if j.get("status") == "1": return int(j["result"])
            print("etherscan bloque", str(j.get("message"))[:80], str(j.get("result"))[:120], flush=True)
        except Exception as e: print("etherscan bloque fallo", str(e)[:120], flush=True)
        time.sleep(2 + 2 * i)
    return None
def ts(b): r = rpc("eth_getBlockByNumber", [hex(b), False]); return int(r["timestamp"], 16) if r else None
def bloque_de(t, lo, hi):
    while hi - lo > 200:
        mid = (lo + hi) // 2; x = ts(mid)
        if x is None: time.sleep(5); continue
        lo, hi = (mid, hi) if x < t else (lo, mid)
    return hi
if FASE == "lista":
    est = f"{D}/lista_estado.json"
    if os.path.exists(est): E = json.load(open(est))
    elif ESK and es_bloque(T0, "after"):          # 24-dic: el RPC público (429) dejaba bloque_de en bucle sin fin
        E = {"b": es_bloque(T0, "after"), "b0": es_bloque(T0, "after"), "b1": es_bloque(min(T1, int(time.time()) - 60), "before"), "paso": 5000}
        json.dump(E, open(est, "w"))
    else:
        ult = int(rpc("eth_blockNumber", []), 16); tu = ts(ult)
        b1 = bloque_de(T1, ult - int((tu - T1) / 0.4) - 500000, ult) if T1 < tu else ult
        b0 = bloque_de(T0, b1 - int((T1 - T0) / 0.3), b1)
        E = {"b": b0, "b0": b0, "b1": b1, "paso": 5000}
    PMAX = 5000 if RPCU else 10000; E["paso"] = min(E["paso"], PMAX); print("bloques", E["b0"], E["b1"], "etherscan" if ESK else ("infura" if RPCU else "rpc"), flush=True)
    out = gzip.open(f"{D}/pares.jsonl.gz", "at"); n = 0
    while E["b"] <= E["b1"] and time.time() < FIN:
        y = min(E["b1"], E["b"] + E["paso"] - 1)
        r = es_logs(E["b"], y) if ESK else rpc("eth_getLogs", [{"address": FAB, "topics": [TOPIC], "fromBlock": hex(E["b"]), "toBlock": hex(y)}], tries=10)
        if not ESK: time.sleep(0.3 if RPCU else 2)
        if r is None:
            fallas = E.get("fallas", 0) + 1; E["fallas"] = fallas
            if fallas > 40: print("getLogs no responde, corto", flush=True); break
            E["paso"] = max(200, E["paso"] // 2); continue
        E["fallas"] = 0
        for x in r:
            a = "0x" + x["topics"][1][-40:]; c = "0x" + x["topics"][2][-40:]; par = "0x" + x["data"][26:66]
            if WBNB not in (a.lower(), c.lower()): continue
            out.write(json.dumps({"tok": c if a.lower() == WBNB else a, "par": par, "bloque": int(x["blockNumber"], 16)}) + "\n"); n += 1
        E["b"] = y + 1
        if len(r) < 2000 and E["paso"] < PMAX: E["paso"] = min(PMAX, int(E["paso"] * 1.3))
        json.dump(E, open(est, "w"))
    out.close(); print("pares nuevos", n, "bloque", E["b"], "de", E["b1"])
    if E["b"] > E["b1"]: open(f"{D}/lista_fin", "w").write("1")
else:
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 3))
    L = [json.loads(l) for l in gzip.open(f"{D}/pares.jsonl.gz", "rt")]
    L = sorted({p["par"]: p for p in L}.values(), key=lambda p: -p["bloque"])[SH::NS]   # más reciente primero
    E = json.load(open(f"{D}/lista_estado.json")); tb0, tb1 = ts(E["b0"]), ts(E["b1"])
    OUT = f"{D}/precio_{SH:02d}.jsonl.gz"; hechas = set()
    if os.path.exists(OUT):
        try:
            for l in gzip.open(OUT, "rt"): hechas.add(json.loads(l)["par"])
        except (EOFError, OSError): pass
    f = gzip.open(OUT, "at"); n = 0
    for p in L:
        if time.time() > FIN: break
        if p["par"] in hechas: continue
        t0 = int(tb0 + (p["bloque"] - E["b0"]) * (tb1 - tb0) / max(1, E["b1"] - E["b0"]))
        sup = rpc("eth_call", [{"to": p["tok"], "data": "0x18160ddd"}, "latest"], tries=3)
        dec = rpc("eth_call", [{"to": p["tok"], "data": "0x313ce567"}, "latest"], tries=3)
        o = dict(p, t=t0, supply=None, v=None)
        try: o["supply"] = int(sup, 16) / 10 ** int(dec, 16)
        except Exception: pass
        o["v"] = velas_hora("bsc", p["par"], t0 - 3600, 169)
        f.write(json.dumps(o) + "\n"); n += 1
        if n % 50 == 0: f.flush(); print("hechas", n, flush=True)
    f.close(); print(f"shard {SH}: hechas {n}, total {len(hechas) + n} de {len(L)}")
    if len(hechas) + n >= len(L): open(f"{D}/precio_{SH:02d}.fin", "w").write("1")
