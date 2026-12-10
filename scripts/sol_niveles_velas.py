"""Fran 10-dic 14:53 UTC: estudiar los 2.083 Solana que pasaron 100k (fotos del escaneo 18-nov..10-dic) contra los
1.707 que llegaron a 30-100k y no siguieron. Baja velas GT 1 min DESDE EL NACIMIENTO de cada pool (curva pump.fun y
pool principal), primeras ~24 h, aunque el escaneo los haya visto tarde. Solo lectura, papel."""
import json, os, time, gzip, urllib.request, urllib.error, datetime as D
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1))
R = os.environ.get("R", "datos/estudios/sol_niveles"); OUT = f"{R}/velas_{SH:02d}.jsonl.gz"
L = json.load(open(f"{R}/lista.json"))[SH::NS]
hechos = set()
if os.path.exists(OUT):
    try:
        for line in gzip.open(OUT, "rt"): hechos.add(json.loads(line)["tok"])
    except Exception: pass
def get(u, tries=7):
    for i in range(tries):
        try:
            time.sleep(2.1)
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(8 * (i + 1))
        except Exception: time.sleep(5)
    return None
iso = lambda s: int(D.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()) if s else None
def velas(pool, tok, ends):
    c = {}
    for b in ends:
        d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={tok}&before_timestamp={b}")
        for r in ((d or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []): c[r[0]] = r
    return sorted(c.values())
f = gzip.open(OUT, "at"); FIN = time.time() + float(os.environ.get("MAXMIN", "330")) * 60
for x in L:
    if x["tok"] in hechos: continue
    if time.time() > FIN: break
    d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{x['tok']}/pools?page=1")
    pools = []
    for p in (d or {}).get("data") or []:
        a = p.get("attributes") or {}
        pools.append(dict(pool=p["id"].split("_", 1)[-1], name=a.get("name"), dex=((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"), cre=iso(a.get("pool_created_at")), liq=float(a.get("reserve_in_usd") or 0)))
    V = {}
    con = sorted([p for p in pools if p["cre"]], key=lambda p: p["cre"])
    curva = next((p for p in con if p["dex"] == "pump-fun"), None)
    main = max([p for p in con if p["dex"] != "pump-fun"] or con or [None], key=lambda p: p["liq"] if p else 0)
    if curva: V[curva["pool"]] = velas(curva["pool"], x["tok"], [curva["cre"] + 60000])
    if main and main is not curva: V[main["pool"]] = velas(main["pool"], x["tok"], [main["cre"] + 60000, main["cre"] + 86400 + 60])
    f.write(json.dumps(dict(x, pools=pools, velas=V)) + "\n"); f.flush()
    print(x["sym"], x["grupo"], len(pools), {k[:6]: len(v) for k, v in V.items()}, flush=True)
f.close()
