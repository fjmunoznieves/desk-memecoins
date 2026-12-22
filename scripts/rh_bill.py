"""Billeteras Robinhood 180 días (22-dic, Fran: seguir a las 100 mejores billeteras, lista renovada, solo contratos limpios).
Para cada token de la muestra rh180 que tiene velas: lee TODOS los Transfer del token (eth_getLogs con filtro de dirección)
desde su creación hasta +DIAS_TOK días. Guarda [bloque, de, a, cantidad] por token. Además fase 'bloques': marca de tiempo cada 200k bloques.
Solo lectura, sin claves. Salida datos/estudios/rh_bill/."""
import json, gzip, os, time, glob, urllib.request
D = "datos/estudios/rh_bill"; os.makedirs(D, exist_ok=True); R = "datos/estudios/rh180"
FASE = os.environ.get("FASE", "transfer"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
DIAS_TOK = float(os.environ.get("DIAS_TOK", 3)); U = "https://rpc.mainnet.chain.robinhood.com"
TR = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
def rpc(m, p, tries=6):
    for i in range(tries):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"], None
            return None, str(r.get("error"))[:200]
        except Exception as e: err = str(e)[:120]; time.sleep(2 + 3 * i)
    return None, err
if FASE == "bloques":
    ult = int(rpc("eth_blockNumber", [])[0], 16); out = {}
    for b in list(range(1, ult, 200000)) + [ult]:
        r, e = rpc("eth_getBlockByNumber", [hex(b), False])
        if r: out[b] = int(r["timestamp"], 16)
    json.dump(out, open(f"{D}/bloques.json", "w")); print("bloques", len(out), "ult", ult)
else:
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); OUT = f"{D}/tr_{SH:02d}.jsonl.gz"
    M = json.load(open(f"{R}/muestra.json")); con = set()
    for fx in glob.glob(f"{R}/velas_*.jsonl.gz"):
        try:
            for l in gzip.open(fx, "rt"):
                o = json.loads(l)
                if o.get("v"): con.add(o["tok"])
        except (EOFError, OSError, ValueError): pass
    hecho = set()
    for fx in glob.glob(f"{D}/tr_*.jsonl.gz"):
        try:
            for l in gzip.open(fx, "rt"): hecho.add(json.loads(l)["tok"])
        except (EOFError, OSError, ValueError): pass
    toks = sorted(con)[SH::NS]; f = gzip.open(OUT, "at"); n = 0; fallos = 0
    ult = int(rpc("eth_blockNumber", [])[0], 16)
    for t in toks:
        if time.time() > FIN: break
        if t in hecho: continue
        b0 = max(1, M[t]["bloque"] - 50); b1 = min(ult, b0 + int(DIAS_TOK * 86400 * 2.3))
        dec, _ = rpc("eth_call", [{"to": t, "data": "0x313ce567"}, "latest"])
        try: dec = int(dec, 16)
        except Exception: dec = 18
        L = []; pila = [(b0, b1)]; ok = True
        while pila:
            a, b = pila.pop()
            r, e = rpc("eth_getLogs", [{"address": t, "topics": [TR], "fromBlock": hex(a), "toBlock": hex(b)}])
            if r is None:
                if b - a > 500: m = (a + b) // 2; pila += [(a, m), (m + 1, b)]; continue
                ok = False; print("fallo", t, a, b, e, flush=True); break
            for x in r:
                if len(x["topics"]) < 3: continue
                try: v = int(x["data"], 16) / 10 ** dec
                except Exception: continue
                L.append([int(x["blockNumber"], 16), "0x" + x["topics"][1][-40:], "0x" + x["topics"][2][-40:], v])
        if not ok: fallos += 1; continue
        L.sort(); f.write(json.dumps({"tok": t, "b0": b0, "b1": b1, "tr": L}) + "\n"); f.flush(); n += 1
    f.close(); print("shard", SH, "nuevos", n, "fallos", fallos, "de", len(toks))
