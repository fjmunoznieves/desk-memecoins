"""Integral 3-dic (Fran 12:54 UTC): velas GT 1 min (detección -10 min a +24 h) de los tokens del escaneo con MC >= 50k al verlos
(universo_escaneos, primera vez) que NO están en la sombra (esos ya tienen velas 1 min). Pool: el de velas15 si existe, si no
DexScreener y luego GeckoTerminal. Sharded para GitHub Actions. Paper, solo lectura."""
import csv, json, os, time, gzip, glob, urllib.request, urllib.error
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
os.makedirs("datos/estudios/universo1m", exist_ok=True)
OUT = f"datos/estudios/universo1m/velas1m_{SH:02d}.jsonl.gz"
first = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["token"] and r["cadena"] in ("solana", "bsc", "robinhood"): first.setdefault(r["token"], r)
def _mc(t):
    try: return float(first[t]["mc"] or 0)
    except ValueError: return 0
ya = set()
for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t"):
    if r["estado"] == "medido" and r["pool"]: ya.add(r["direccion"])
POOL = {}
for fn in glob.glob("datos/estudios/universo/velas15_*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try:
                d = json.loads(l)
                if d.get("info"): POOL[d["tok"]] = d["info"]
            except ValueError: pass
    except (EOFError, OSError): pass
toks = sorted(t for t in first if _mc(t) >= 50000 and t not in ya)[SH::NS]
hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError, ValueError): pass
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
    lote = toks[i:i + 10]; por = {t: POOL[t] for t in lote if t in POOL}
    falta = [t for t in lote if t not in por]
    for ch in {first[t]["cadena"] for t in falta}:
        sub = [t for t in falta if first[t]["cadena"] == ch]
        d = get(f"https://api.dexscreener.com/tokens/v1/{ch}/{','.join(sub)}") or []
        for p in d:
            a = (p.get("baseToken") or {}).get("address")
            if a in sub and ((p.get("liquidity") or {}).get("usd") or 0) >= ((por.get(a) or {}).get("liq") or -1):
                por[a] = dict(pool=p["pairAddress"], liq=(p.get("liquidity") or {}).get("usd") or 0, creado=p.get("pairCreatedAt"), dex=p.get("dexId"))
        time.sleep(1.0)
    for t in lote:
        if time.time() > FIN: break
        r = first[t]; ts = int(r["ts"]); info = por.get(t)
        if not info:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/tokens/{t}/pools?page=1"); time.sleep(2.1)
            if d and d.get("data"):
                p0 = d["data"][0]; a = p0.get("attributes") or {}
                info = dict(pool=a.get("address") or p0["id"].split("_", 1)[-1], liq=float(a.get("reserve_in_usd") or 0), creado=a.get("pool_created_at"))
        v = []
        if info:
            for bt in (ts + 1000 * 60, ts + 1450 * 60):
                d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/pools/{info['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={bt}")
                if d: v += d["data"]["attributes"]["ohlcv_list"]
                time.sleep(2.1)
            v = sorted({tuple(c) for c in v if ts - 600 <= c[0] <= ts + 86400})
        f.write(json.dumps({"tok": t, "ts": ts, "cadena": r["cadena"], "mc": r["mc"], "info": info, "v": v}) + "\n"); f.flush(); n += 1
f.close(); print("shard", SH, "nuevos", n, "pendientes", len(toks) - n)
