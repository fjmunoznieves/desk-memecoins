"""Velas GeckoTerminal de 5 min, 25 h desde la 1.ª vista del escaneo, para los tokens limpios medibles del rescate (21-dic).
El grabador cubre solo unas horas por token; estas velas completan la salida a 24 h.
Entrada: datos/estudios/t150/rescate_entradas.json {"cadena|token": ts}. Argumento: cadena.
Salida: datos/estudios/t150/velasR_<cadena>.json.gz (guarda cada 50; retoma)."""
import json, gzip, os, sys, time, urllib.request
ch = sys.argv[1]; E = json.load(open(os.environ.get("ENT", "datos/estudios/t150/rescate_entradas.json")))
out = os.environ.get("OUT") or f"datos/estudios/t150/velasR_{ch}.json.gz"
V = json.load(gzip.open(out, "rt")) if os.path.exists(out) else {}
def get(u):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "desk-scan"}), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(10 + 10 * i)
    return None
n = 0
for k, ts in E.items():
    c, t = k.split("|", 1)
    if c != ch or t in V: continue
    p = get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/tokens/{t}/pools?page=1")
    pools = (p or {}).get("data") or []
    if not pools: V[t] = {"pool": None, "v": []}
    else:
        pool = pools[0]["attributes"]["address"]; time.sleep(2.1)
        o = get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}/ohlcv/minute?aggregate=5&limit=300&before_timestamp={int(ts) + 25 * 3600}&currency=usd&token={t}")
        V[t] = {"pool": pool, "v": ((o or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if o else None}
    time.sleep(2.1); n += 1
    if n % 50 == 0:
        json.dump(V, gzip.open(out, "wt")); print(ch, len(V), flush=True)
json.dump(V, gzip.open(out, "wt")); print(ch, "fin", len(V))
