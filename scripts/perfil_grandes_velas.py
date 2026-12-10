"""Fran 10-dic 01:00 UTC: "enfócate en los que hacen x2..x40, seguramente no estaban en tu población".
Perfil de los grandes al verlos (escaneos 18-nov..9-dic, primera foto): Solana MC<45k + v5/MC>=5,34 % + edad<=1,3 h;
BSC v5/MC>=3,46 % + edad<=2,5 h; RH v5/MC>=1,79 % + edad<=0,5 h. Baja velas GT 1 min (-10 min..+24 h) de TODOS los tokens
con ese perfil (también los que el escaneo no volvió a ver: sin esto hay sesgo de supervivencia). Paper, solo lectura."""
import json, os, time, gzip, urllib.request, urllib.error
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
D = "datos/estudios/perfil_grandes"; OUT = f"{D}/velas_{SH:02d}.jsonl.gz"
L = json.load(open(f"{D}/lista.json"))[SH::NS]
hecho = set()
if os.path.exists(OUT):
    try:
        for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["tok"])
    except (EOFError, OSError, ValueError): pass
def get(u, tries=6):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(4)
    return None
def velas(cad, pool, tok, ts):
    v = []
    for bt in (ts + 1000 * 60, ts + 1450 * 60):
        d = get(f"https://api.geckoterminal.com/api/v2/networks/{cad}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={tok}&before_timestamp={bt}")
        if d: v += d["data"]["attributes"]["ohlcv_list"]
        time.sleep(2.1)
    return sorted({tuple(c) for c in v if ts - 600 <= c[0] <= ts + 86400})
f = gzip.open(OUT, "at"); n = 0
for x in L:
    if time.time() > FIN: break
    if x["tok"] in hecho: continue
    d = get(f"https://api.geckoterminal.com/api/v2/networks/{x['cad']}/tokens/{x['tok']}/pools?page=1"); time.sleep(2.1)
    pools = []
    for p in (d or {}).get("data") or []:
        a = p.get("attributes") or {}
        pools.append(dict(pool=a.get("address") or p["id"].split("_", 1)[-1], dex=((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"), creado=a.get("pool_created_at"), liq=float(a.get("reserve_in_usd") or 0)))
    v, usado = [], None
    for p in pools[:3]:   # el pool que tenga velas en los primeros 5 min tras verlo
        v = velas(x["cad"], p["pool"], x["tok"], x["ts"])
        if any(x["ts"] <= c[0] <= x["ts"] + 300 for c in v): usado = p; break
    f.write(json.dumps(dict(x, pools=pools, usado=usado, v=v)) + "\n"); f.flush(); n += 1
f.close(); print("shard", SH, "nuevos", n)
