# totalSupply + decimals de todos los tokens de la muestra rh180 (solo lectura, RPC público de Robinhood)
import json, gzip, glob, time, urllib.request, os
U = "https://rpc.mainnet.chain.robinhood.com"
toks = sorted({json.loads(l)["tok"].lower() for f in glob.glob("datos/estudios/rh_bill/base_out_*.jsonl.gz") for l in gzip.open(f, "rt")})
out = {}
def lote(ts):
    b = []
    for i, t in enumerate(ts):
        b.append({"jsonrpc": "2.0", "id": 2 * i, "method": "eth_call", "params": [{"to": t, "data": "0x18160ddd"}, "latest"]})
        b.append({"jsonrpc": "2.0", "id": 2 * i + 1, "method": "eth_call", "params": [{"to": t, "data": "0x313ce567"}, "latest"]})
    for k in range(5):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(U, data=json.dumps(b).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"}), timeout=60))
            return {x["id"]: x.get("result") for x in r}
        except Exception as e:
            print("reintento", e); time.sleep(3 + 3 * k)
    return {}
for i in range(0, len(toks), 50):
    ts = toks[i:i + 50]; R = lote(ts)
    for j, t in enumerate(ts):
        s, d = R.get(2 * j), R.get(2 * j + 1)
        try: out[t] = [int(s, 16), int(d, 16) if d and d != "0x" else 18]
        except Exception: out[t] = None
    print(i, len(out), flush=True)
os.makedirs("datos/estudios/fran23", exist_ok=True)
json.dump(out, open("datos/estudios/fran23/supply_rh.json", "w"))
print("ok", sum(v is not None for v in out.values()), len(out))
