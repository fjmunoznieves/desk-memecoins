"""Fran 31-dic: cuánto tiempo mantener (1..20 min) en señales BSC minuto 1 (papel filtro=si cerradas). Precio y liquidez del par desde
eventos Sync (getLogs, endpoint público nodereal), sin firmar nada. Salida datos/estudios/quien/bsc_salidas.tsv"""
import json, urllib.request, csv, time, datetime as D, concurrent.futures as F, threading, os, sys
US = [u for u in [os.environ.get("BSC_RPC_URL"), "https://bsc-rpc.publicnode.com", "https://bsc.drpc.org", "https://bsc-mainnet.nodereal.io/v1/64a9df0874fb4a93b9d0a3849de012d3"] if u]
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
def rpc(m, p):
    for i in range(12):
        U = US[i % len(US)]
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(1 + i)
head = int(rpc("eth_blockNumber", []), 16); cache = {}; LKc = threading.Lock()
def ts(b):
    if b not in cache:
        v = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
        with LKc: cache[b] = v
    return cache[b]
def blk(t):
    lo, hi = head - 3000000, head
    while lo < hi:
        m = (lo + hi) // 2
        if ts(m) < t: lo = m + 1
        else: hi = m
    return lo
R = [r for r in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if r.get("sombra_filtro") == "si" and r["estado"] == "cerrada"]
os.makedirs("datos/estudios/quien", exist_ok=True)
out = open("datos/estudios/quien/bsc_salidas.tsv", "w"); LK = threading.Lock()
out.write("t\tcontrato\tpar\tmotivo\tusd20\tliq0_bnb\t" + "\t".join(f"m{n}" for n in range(1, 21)) + "\t" + "\t".join(f"l{n}" for n in (5, 10, 15, 20)) + "\n")
def uno(r):
    try:
        par = r["par"].lower()
        t0 = rpc("eth_call", [{"to": par, "data": "0x0dfe1681"}, "latest"]); w0 = ("0x" + t0[-40:]).lower() == WBNB
        t = int(D.datetime.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=D.timezone.utc).timestamp())
        c = blk(t); fin = c + 3000
        L = rpc("eth_getLogs", [{"address": par, "fromBlock": hex(c), "toBlock": hex(fin), "topics": [SYNC]}]) or []
        pts = []
        for x in L:
            d = x["data"][2:]; a = int(d[:64], 16); b = int(d[64:128], 16)
            rw, rt = (a, b) if w0 else (b, a)
            if rt: pts.append((int(x["blockNumber"], 16), rw / rt, rw / 1e18))
        if not pts: raise Exception("sin Sync")
        tc = ts(c); bpm = (ts(fin) - tc) / 3000  # segundos por bloque medidos
        pe, l0 = pts[0][1], pts[0][2]
        ms, ls = [], {}
        for n in range(1, 21):
            lim = c + int(n * 60 / bpm)
            q = [p for p in pts if p[0] <= lim]
            ms.append(round(q[-1][1] / pe, 4) if q else "")
            if n in (5, 10, 15, 20): ls[n] = round(q[-1][2] / l0, 4) if q else ""
        with LK:
            out.write(f"{r['t_senal_utc']}\t{r['contrato']}\t{par}\t{r['motivo']}\t{r['usd20']}\t{round(l0,4)}\t" + "\t".join(map(str, ms)) + "\t" + "\t".join(str(ls[n]) for n in (5, 10, 15, 20)) + "\n"); out.flush()
    except Exception as e: print("err", r["contrato"], e, flush=True)
with F.ThreadPoolExecutor(4) as P: list(P.map(uno, R))
print("listo")
