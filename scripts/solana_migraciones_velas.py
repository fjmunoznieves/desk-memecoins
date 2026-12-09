"""Velas GT de 1 min del pool post-migración para TODAS las migraciones que vio el grabador (sin filtro del escaneo: sin sesgo de supervivencia).
Entrada datos/estudios/solana_migraciones/migraciones_grabador.json {mint: ts migración}. Salida velas.jsonl.gz (reanudable). Solo lectura."""
import json, gzip, os, time, urllib.request, urllib.error
D = os.environ.get("MIG_DIR", "datos/estudios/solana_migraciones"); OUT = f"{D}/velas.jsonl.gz"  # 8-dic: también plataformas (MIG_DIR=datos/estudios/plat)
mig = json.load(open(f"{D}/migraciones_grabador.json")); hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError, ValueError): pass
def get(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(8 * (i + 1))
        except Exception: time.sleep(4)
G = "https://api.geckoterminal.com/api/v2/networks/solana"
f = gzip.open(OUT, "at"); n = 0; T0 = time.time(); MAXS = float(os.environ.get("MAX_MIN", "1e9")) * 60  # corte limpio (no matar el proceso: daña el .gz)
for t, ts in sorted(mig.items(), key=lambda x: x[1]):
    if t in hecho: continue
    if time.time() - T0 > MAXS: break
    d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(2.2)
    P = [(p["attributes"]["address"], ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"), p["attributes"].get("pool_created_at")) for p in (d or {}).get("data") or []]
    amm = [p for p in P if p[1] and p[1] not in ("pump-fun", "meteora-dbc", "raydium-launchlab")]  # pool post-graduación, no la curva
    v = []
    if amm:
        hasta = min(int(ts) + 1000 * 60, int(time.time()))
        r = get(f"{G}/pools/{amm[0][0]}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={hasta}"); time.sleep(2.2)
        v = sorted(((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))
    f.write(json.dumps({"tok": t, "mig_ts": ts, "pool": amm[0][0] if amm else None, "dex": amm[0][1] if amm else None, "v": v}) + "\n"); f.flush(); n += 1
f.close(); print("nuevos", n)
