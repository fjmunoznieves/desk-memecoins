"""Velas GT 1 min de los 60 min ANTES de cada entrada de consenso (el archivo velas_cons solo guarda desde ts-120)."""
import json, time, urllib.request
C = json.load(open("datos/estudios/integral/consensos_gt.json"))
OUT = "datos/estudios/integral/previas_60m.json"
try: R = json.load(open(OUT))
except Exception: R = {}
def get(u):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=20))
        except Exception as ex:
            time.sleep(6 * (i + 1))
    return None
for tok, ts, sym, *_r in C:
    pool = _r[2]; k = f"{tok}|{ts}"
    if k in R: continue
    d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit=70&currency=usd&token={tok}&before_timestamp={ts}")
    R[k] = sorted(d["data"]["attributes"]["ohlcv_list"]) if d else None
    json.dump(R, open(OUT, "w")); time.sleep(2.2)
print(len(R), sum(1 for v in R.values() if v))
