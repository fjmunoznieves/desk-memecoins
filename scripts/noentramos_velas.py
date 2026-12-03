"""Integral 3-dic: velas GT 1 min (detección -10 min a +24 h) de TODOS los tokens que el escaneo vio y no compramos
(estudio_reglas_sombra, estado 'medido', primera detección). Sharded para GitHub Actions. Paper, solo lectura."""
import csv, json, os, time, gzip, urllib.request
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
os.makedirs("datos/estudios/noentramos", exist_ok=True)
OUT = f"datos/estudios/noentramos/velas_{SH:02d}.jsonl.gz"
rows = [r for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t") if r["estado"] == "medido" and r["pool"]]
rows.sort(key=lambda r: int(r["ts"])); first = {}
for r in rows: first.setdefault(r["direccion"], r)
toks = sorted(first)[SH::NS]
hecho = set()
if os.path.exists(OUT):
    for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
def get(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(4)
    return None
NET = {"solana": "solana", "bsc": "bsc", "robinhood": "robinhood"}
f = gzip.open(OUT, "at"); n = 0
for t in toks:
    if t in hecho: continue
    if time.time() > FIN: break
    r = first[t]; ts = int(r["ts"]); net = NET.get(r["cadena"], r["cadena"]); v = []
    for bt in (ts + 1000 * 60, ts + 1450 * 60):
        d = get(f"https://api.geckoterminal.com/api/v2/networks/{net}/pools/{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={bt}")
        if d: v += d["data"]["attributes"]["ohlcv_list"]
        time.sleep(2.1)
    v = sorted({tuple(c) for c in v if ts - 600 <= c[0] <= ts + 86400})
    f.write(json.dumps({"tok": t, "ts": ts, "cadena": r["cadena"], "pool": r["pool"], "v": v}) + "\n"); f.flush(); n += 1
f.close(); print("shard", SH, "nuevos", n, "de", len(toks))
