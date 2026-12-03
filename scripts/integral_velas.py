"""Integral jueves (3-dic): velas GT de los consensos en vivo desde la entrada. 1 min las primeras ~50 h, 15 min hasta 10 d. Solo lectura."""
import json, os, sys, time, urllib.request
SRC = sys.argv[1]; OUT = "datos/estudios/integral/velas_cons.json"
C = json.load(open(SRC)); V = json.load(open(OUT)) if os.path.exists(OUT) else {}
def get(u):
    for k in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk/1.0", "Accept": "application/json"}), timeout=30))
        except Exception as e:
            time.sleep(8 * (k + 1))
    return None
for i, (tok, ts, sym, *_r) in enumerate(C):
    pool = _r[2] if len(_r) > 2 else ""
    key = f"{tok}|{ts}"
    if key in V or not pool: continue
    m1 = []
    for j in range(3):  # 3 x 1000 min
        before = ts + (j + 1) * 1000 * 60
        d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={tok}&before_timestamp={before}")
        time.sleep(2.2)
        try: m1 += d["data"]["attributes"]["ohlcv_list"]
        except Exception: pass
    d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=15&limit=1000&currency=usd&token={tok}&before_timestamp={ts + 10*86400}")
    time.sleep(2.2)
    try: m15 = d["data"]["attributes"]["ohlcv_list"]
    except Exception: m15 = []
    V[key] = {"m1": sorted({tuple(x) for x in m1 if x[0] >= ts - 120}), "m15": sorted({tuple(x) for x in m15 if x[0] >= ts - 900})}
    if i % 10 == 0:
        json.dump(V, open(OUT, "w")); print(i, sym, len(V[key]["m1"]), len(V[key]["m15"]), flush=True)
json.dump(V, open(OUT, "w")); print("fin", len(V))
