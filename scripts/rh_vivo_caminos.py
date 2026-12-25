"""25-dic: caminos de precio de las señales RH minuto 1 en vivo (datos/rh_min1_papel.tsv), 40 min tras la señal,
para probar salidas (TP/piso/tiempo) sobre lo medido en vivo. Solo lectura (getLogs del PoolManager v4)."""
import json, csv, time, urllib.request, gzip, os
U = "https://rpc.mainnet.chain.robinhood.com"
PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
MODL = "0xf208f4912782fd25c7f114ca3723a2d5dd6f3bcc3ac8db5af63baa85f711d5ec"
OUT = "datos/estudios/fran23/rh_vivo_caminos.jsonl.gz"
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
f = gzip.open(OUT, "at"); n = 0; FIN = time.time() + 50 * 60
for r in F:
    if time.time() > FIN: break
    import calendar; t0 = calendar.timegm(time.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    b0 = bloque(t0 - 5); b1 = b0 + int(2700 / bt); ta, tb = ts(b0), ts(min(b1, lat))
    L = []; a = b0
    while a <= min(b1, lat):
        c = min(a + 50000, b1, lat)
        x = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(a), "toBlock": hex(c), "topics": [[SWAP, MODL], r["pool"]]}])
        if x is None: break
        L += x; a = c + 1
    pe = float(r["p_entrada"]); cam = []; rem = []
    for x in L:
        b = int(x["blockNumber"], 16); t = ta + (b - b0) * (tb - ta) / max(1, min(b1, lat) - b0) - t0
        d = x["data"][2:]
        if x["topics"][0] == MODL:
            if s(d[128:192]) < 0: rem.append(round(t, 1))
            continue
        q = (int(d[128:192], 16) / 2 ** 96) ** 2
        if q: cam.append([round(t, 1), q])
    if cam:   # orientación: la que queda más cerca del precio de entrada
        import math
        d1 = min(abs(math.log(c[1] / pe)) for c in cam); d2 = min(abs(math.log((1 / c[1]) / pe)) for c in cam)
        if d2 < d1: cam = [[c[0], 1 / c[1]] for c in cam]
    f.write(json.dumps({"pool": r["pool"], "tok": r["contrato"], "t": r["t_senal_utc"], "pe": pe, "cam": cam, "rem": rem}) + "\n"); n += 1
    if n % 25 == 0: f.flush(); print("hechas", n, flush=True)
f.close(); print("hechas", n)
