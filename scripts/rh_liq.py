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
OUT = "datos/estudios/fran23/rh_liq.jsonl"
F = [r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if r["p_entrada"]]
print("señales", len(F), flush=True)
out = open(OUT, "w"); n = 0
for r in F:
    t0 = calendar.timegm(time.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    try: b0 = bloque(t0 - 5)
    except Exception as e: print("salto", r["pool"][:12], str(e)[:60], flush=True); continue
    b1 = min(b0 + int(120 / bt), lat)
    x = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0), "toBlock": hex(b1), "topics": [SWAP, r["pool"]]}])
    if not x: continue
    d = x[0]["data"][2:]; sp = int(d[128:192], 16); L = int(d[192:256], 16)
    r0 = L * 2 ** 96 / sp / 1e18 if sp else None; r1 = L * sp / 2 ** 96 / 1e18
    out.write(json.dumps({"pool": r["pool"], "t": r["t_senal_utc"], "hooks": r.get("hooks", ""), "L": L, "sp": sp, "r0": r0, "r1": r1}) + "\n"); n += 1; out.flush()
out.close(); print("hechas", n)
