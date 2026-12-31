"""Fran 31-dic: W-R/W BSC y RH sin datos en el grabador -> compradores de fuera leídos de la cadena (Transfer del token
desde/hacia el pool). Compra = transfer pool->billetera; venta = billetera->pool. Ventana compras -5..+20 min, ventas hasta +60 min.
Solo lectura. Entrada datos/estudios/quien/wr_sin_datos.tsv (regla, cadena, token, pool, t_entrada, usd20)."""
import json, urllib.request, csv, time, os, sys, collections, threading, concurrent.futures as F
CAD = sys.argv[1]
US = {"bsc": [u for u in [os.environ.get("BSC_RPC_URL"), "https://bsc-rpc.publicnode.com", "https://bsc.drpc.org"] if u],
      "robinhood": ["https://rpc.mainnet.chain.robinhood.com"]}[CAD]
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
TR = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
def rpc(m, p):
    for i in range(10):
        try:
            q = urllib.request.Request(US[i % len(US)], data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(1.5 * (i + 1))
head = int(rpc("eth_blockNumber", []), 16); cache = {}
def ts(b):
    if b not in cache: cache[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return cache[b]
def blk(t):
    lo, hi = (1 if os.environ.get("DESDE1") else max(1, head - 20000000)), head
    while lo < hi:
        m = (lo + hi) // 2
        if ts(m) < t: lo = m + 1
        else: hi = m
    return lo
R = [r for r in csv.DictReader(open(os.environ.get("ENTRADA", "datos/estudios/quien/wr_sin_datos.tsv")), delimiter="\t") if r["cadena"] == CAD]
SH, NS = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARD", "1")); R = R[SH::NS]
LK = threading.Lock(); out = open(f"/tmp/{os.environ.get('SALIDA','wr_cadena')}_{CAD}.tsv", "w"); BJ = open(f"/tmp/{os.environ.get('SALIDA','wr_cadena')}_{CAD}.jsonl", "w")
out.write("regla\tcadena\ttoken\tt_entrada\tusd20\ttransfers\tcompradores\tvendedores\n")
def uno(r):
    try:
        te = int(float(r["t_entrada"])); pool = (PM if len(r["pool"]) == 66 else r["pool"]).lower()
        a, b = blk(te - 300), blk(te + 3600); c20 = blk(te + 1200)
        L = []; s = a
        while s <= b:
            e = min(b, s + 4999); L += rpc("eth_getLogs", [{"address": r["token"], "fromBlock": hex(s), "toBlock": hex(e), "topics": [TR]}]) or []; s = e + 1
        ev = []
        for x in L:
            f = "0x" + x["topics"][1][-40:]; t = "0x" + x["topics"][2][-40:]; bn = int(x["blockNumber"], 16)
            if f == pool: ev.append((bn, "B", t))
            elif t == pool: ev.append((bn, "S", f))
        comp = {w for bn, k, w in ev if k == "B" and bn <= c20}
        vend = {w for bn, k, w in ev if k == "S"}
        with LK:
            BJ.write(json.dumps({"tok": r["token"], "regla": r["regla"], "ev": [[bn - a, k, w] for bn, k, w in ev]}) + "\n"); BJ.flush()
            out.write(f"{r['regla']}\t{CAD}\t{r['token']}\t{r['t_entrada']}\t{r['usd20']}\t{len(L)}\t{len(comp)}\t{len(comp & vend)}\n"); out.flush()
    except Exception as e: print("err", r["token"], e, flush=True)
with F.ThreadPoolExecutor(3) as P: list(P.map(uno, R))
print("listo", CAD)
