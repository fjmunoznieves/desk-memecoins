"""Velas GeckoTerminal (15 min, 25 h desde la entrada) de los tokens limpios que cruzaron 150k creíble.
Entrada: datos/estudios/t150/entradas.json {"cadena|token": [ts, mc, liq, sym]}. Argumento: cadena (solana/bsc/robinhood).
Salida: datos/estudios/t150/velas_<cadena>.json.gz (se guarda cada 50 tokens; retoma si ya existe)."""
import json, gzip, os, sys, time, urllib.request
ch = sys.argv[1]; E = json.load(open("datos/estudios/t150/entradas.json"))
out = f"datos/estudios/t150/velas50_{ch}.json.gz"
V = json.load(gzip.open(out, "rt")) if os.path.exists(out) else {}
def get(u):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "desk-scan"}), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(10 + 10 * i)
    return None
red = {"solana": "solana", "bsc": "bsc", "robinhood": "robinhood"}[ch]
n = 0
for k, ent in E.items():
    ts, mc, liq, sym = ent[:4]; ts = ent[4] if len(ent) > 4 else ts   # 21-dic Fran: desde 50k de MC
    c, t = k.split("|", 1)
    if c != ch or t in V: continue
    p = get(f"https://api.geckoterminal.com/api/v2/networks/{red}/tokens/{t}/pools?page=1")
    pools = (p or {}).get("data") or []
    if not pools: V[t] = {"pool": None, "v": []}
    else:
        pool = pools[0]["attributes"]["address"]; time.sleep(2.1)
        o = get(f"https://api.geckoterminal.com/api/v2/networks/{red}/pools/{pool}/ohlcv/minute?aggregate=15&limit=110&before_timestamp={int(ts) + 25 * 3600}&currency=usd&token={t}")
        V[t] = {"pool": pool, "v": ((o or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if o else None}
    time.sleep(2.1); n += 1
    if n % 50 == 0:
        json.dump(V, gzip.open(out, "wt")); print(ch, len(V), flush=True)
json.dump(V, gzip.open(out, "wt")); print(ch, "fin", len(V))
