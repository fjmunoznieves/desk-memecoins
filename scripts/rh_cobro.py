"""25-dic: control de realidad RH. Para cada señal RH minuto 1 en vivo (datos/rh_min1_papel.tsv), baja los Swap del pool
(PoolManager v4) y los Transfer del token desde la señal hasta ~8 min después, junta por tx y mide por billetera
cuánto ETH puso y sacó, y qué parte de sus tokens vendió. Para ver si los que entraron como la regla cobraron de verdad.
Solo lectura."""
import json, csv, time, urllib.request, gzip, os, calendar, collections
U = "https://rpc.mainnet.chain.robinhood.com"
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
OUT = "datos/estudios/fran23/rh_cobro.jsonl.gz"
VEN = int(os.environ.get("VEN_S", 480))
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
            print("err", m, str(r.get("error"))[:150], flush=True)
        except Exception as e: print("fallo", m, str(e)[:120], flush=True)
        time.sleep(1 + 2 * i)
def ts(b): return int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v
ad = lambda t: "0x" + t[-40:]
lat = int(rpc("eth_blockNumber", []), 16); tl = ts(lat); tp = ts(lat - 200000); bt = (tl - tp) / 200000
print("bloque", lat, "seg/bloque", round(bt, 4), flush=True)
def bloque(t):
    lo, hi = lat - int((tl - t) / bt) - 20000, lat
    while hi - lo > 50:
        mid = (lo + hi) // 2
        if ts(mid) < t: lo = mid
        else: hi = mid
    return lo
hechos = set()
if os.path.exists(OUT):
    for l in gzip.open(OUT, "rt"): hechos.add(json.loads(l)["pool"])
F = [r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if r["p_entrada"] and r["pool"] not in hechos]
print("señales", len(F), flush=True)
f = gzip.open(OUT, "at"); n = 0; FIN = time.time() + 100 * 60
for r in F:
    if time.time() > FIN: break
    t0 = calendar.timegm(time.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    b0 = bloque(t0 - 5); b1 = min(b0 + int((VEN + 30) / bt), lat); ta = ts(b0)
    tok = r["contrato"].lower()
    sw = []; tr = []; a = b0; ok = True
    while a <= b1:
        c = min(a + 50000, b1)
        x = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(a), "toBlock": hex(c), "topics": [SWAP, r["pool"]]}])
        y = rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a), "toBlock": hex(c), "topics": [TRF]}])
        if x is None or y is None: ok = False; break
        sw += x; tr += y; a = c + 1
    if not ok: continue
    TX = collections.defaultdict(lambda: {"sw": [], "tr": [], "b": 0})
    for x in sw:
        d = x["data"][2:]; TX[x["transactionHash"]]["sw"].append((s(d[0:64]), s(d[64:128]))); TX[x["transactionHash"]]["b"] = int(x["blockNumber"], 16)
    for x in tr:
        TX[x["transactionHash"]]["tr"].append((ad(x["topics"][1]), ad(x["topics"][2]), int(x["data"], 16)))
    W = {}
    for h, x in TX.items():
        if not x["sw"]: continue
        t = (x["b"] - b0) * bt + (ta - t0)
        a0 = sum(v[0] for v in x["sw"]); a1 = sum(v[1] for v in x["sw"])
        de = [q for q in x["tr"] if q[0] == PM]; aa = [q for q in x["tr"] if q[1] == PM]
        if de and not aa:     # compra: el token sale del PoolManager hacia la billetera
            q = max(de, key=lambda q: q[2]); w = q[1]; tk = q[2]
            eth = max(abs(a0), abs(a1)) if False else None
            W.setdefault(w, {"t1": t, "ein": 0, "eout": 0, "tin": 0, "tout": 0, "d": []})["d"].append(("c", round(t, 1), a0, a1, tk))
        elif aa and not de:   # venta: el token entra al PoolManager desde la billetera
            q = max(aa, key=lambda q: q[2]); w = q[0]; tk = q[2]
            W.setdefault(w, {"t1": None, "ein": 0, "eout": 0, "tin": 0, "tout": 0, "d": []})["d"].append(("v", round(t, 1), a0, a1, tk))
    f.write(json.dumps({"pool": r["pool"], "tok": tok, "t": r["t_senal_utc"], "pe": float(r["p_entrada"]),
                        "w": {w: q["d"] for w, q in W.items()}}) + "\n"); n += 1
    if n % 25 == 0: f.flush(); print("hechas", n, flush=True)
f.close(); print("hechas", n)
