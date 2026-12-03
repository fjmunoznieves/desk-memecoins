"""Integral 3-dic: velas GT 15 min (detección a +10 d) de TODOS los tokens que vio el escaneo (universo_escaneos, primera vez).
Pool por DexScreener (30 tokens por llamada). Sharded para GitHub Actions. Paper, solo lectura."""
import csv, json, os, time, gzip, urllib.request, urllib.error
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
os.makedirs("datos/estudios/universo", exist_ok=True)
OUT = f"datos/estudios/universo/velas15_{SH:02d}.jsonl.gz"
first = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["token"] and r["cadena"] in ("solana", "bsc", "robinhood"): first.setdefault(r["token"], r)
def _mc(t):
    try: return float(first[t]["mc"] or 0)
    except ValueError: return 0
# grupo de interés de Fran (MC >= 50k al verlos) primero; el resto después
toks = sorted(first, key=lambda t: (0 if 30000 <= _mc(t) < 100000 else 1 if _mc(t) >= 100000 else 2, t))[SH::NS]
hecho = set()
if os.path.exists(OUT):
    for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
toks = [t for t in toks if t not in hecho]
def get(u, tries=6):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(4)
    return None
f = gzip.open(OUT, "at"); n = 0
for i in range(0, len(toks), 10):
    if time.time() > FIN: break
    lote = toks[i:i + 10]; por = {}
    for ch in {first[t]["cadena"] for t in lote}:
        sub = [t for t in lote if first[t]["cadena"] == ch]
        d = get(f"https://api.dexscreener.com/tokens/v1/{ch}/{','.join(sub)}") or []
        for p in d:
            a = (p.get("baseToken") or {}).get("address")
            if a in sub and ((p.get("liquidity") or {}).get("usd") or 0) >= ((por.get(a) or {}).get("liq") or -1):
                por[a] = dict(pool=p["pairAddress"], liq=(p.get("liquidity") or {}).get("usd") or 0, creado=p.get("pairCreatedAt"), dex=p.get("dexId"))
        time.sleep(1.0)
    for t in lote:
        if time.time() > FIN: break
        r = first[t]; ts = int(r["ts"]); info = por.get(t)
        if not info:   # DexScreener no lista pares de tokens chicos/muertos: pool por GeckoTerminal
            d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/tokens/{t}/pools?page=1")
            time.sleep(2.1)
            if d and d.get("data"):
                p0 = d["data"][0]; a = p0.get("attributes") or {}
                info = dict(pool=a.get("address") or p0["id"].split("_", 1)[-1], liq=float(a.get("reserve_in_usd") or 0), creado=a.get("pool_created_at"), dex=((p0.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"))
        v = []
        if info:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/pools/{info['pool']}/ohlcv/minute?aggregate=15&limit=1000&currency=usd&token={t}&before_timestamp={ts + 10 * 86400}")
            if d: v = sorted(c for c in d["data"]["attributes"]["ohlcv_list"] if ts - 900 <= c[0] <= ts + 10 * 86400)
            time.sleep(2.1)
        f.write(json.dumps({"tok": t, "ts": ts, "cadena": r["cadena"], "info": info, "v": v}) + "\n"); f.flush(); n += 1
f.close(); print("shard", SH, "nuevos", n, "pendientes", len(toks) - n)
