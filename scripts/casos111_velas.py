"""Fran 10-dic 13:27 UTC: revisar minuto a minuto los 111 tokens que hicieron >=x3 (escaneos 18-nov..9-dic).
Baja velas GT 1 min del pool principal (-8 h..+24 h desde la 1.a vista) y del pool mas antiguo (nacimiento),
mas el suministro del token. Solo lectura, papel."""
import json, os, time, gzip, urllib.request, urllib.error, datetime as D
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1))
R = "datos/estudios/casos111"; OUT = f"{R}/velas_{SH:02d}.jsonl.gz"
L = json.load(open(f"{R}/lista.json"))[SH::NS]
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
def velas(cad, pool, tok, ends):
    c = {}
    for b in ends:
        d = get(f"https://api.geckoterminal.com/api/v2/networks/{cad}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={tok}&before_timestamp={b}")
        for r in ((d or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []): c[r[0]] = r
    return sorted(c.values())
f = gzip.open(OUT, "wt")
for x in L:
    tk = x["tok"].lower() if x["tok"].startswith("0x") else x["tok"]; ts = x["ts"]
    d = get(f"https://api.geckoterminal.com/api/v2/networks/{x['cad']}/tokens/{tk}/pools?page=1")
    pools = []
    for p in (d or {}).get("data") or []:
        a = p.get("attributes") or {}
        pools.append(dict(pool=p["id"].split("_", 1)[-1], name=a.get("name"), dex=((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id"), cre=iso(a.get("pool_created_at")), liq=float(a.get("reserve_in_usd") or 0)))
    t = get(f"https://api.geckoterminal.com/api/v2/networks/{x['cad']}/tokens/{tk}")
    a = ((t or {}).get("data") or {}).get("attributes") or {}
    try: sup = float(a.get("normalized_total_supply") or 0) or float(a["fdv_usd"]) / float(a["price_usd"])
    except Exception: sup = None
    V = {}
    if pools:
        pre = [p for p in pools if p["cre"] and p["cre"] <= ts + 600] or pools
        main = max(pre, key=lambda p: p["liq"])
        V[main["pool"]] = velas(x["cad"], main["pool"], tk, [ts + 86400 + 60, ts + 86400 + 60 - 60000])
        early = min([p for p in pools if p["cre"]], key=lambda p: p["cre"], default=None)
        if early and early["pool"] != main["pool"] and early["cre"] < ts:
            V[early["pool"]] = velas(x["cad"], early["pool"], tk, [min(ts + 600, early["cre"] + 60000)])
        x["main"] = main["pool"]
    f.write(json.dumps(dict(x, pools=pools, sup=sup, velas=V)) + "\n"); f.flush()
    print(x["sym"], len(pools), {k[:6]: len(v) for k, v in V.items()}, flush=True)
f.close()
