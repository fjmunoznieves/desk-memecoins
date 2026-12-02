# Estudio X (Fran 2-dic): ubicar cada post en el recorrido del precio del propio token, con velas de 1 minuto.
# Sin umbrales: piso = mínimo antes del máximo de la ventana; pos = (ln p_post - ln piso)/(ln max - ln piso).
# pos<0: antes del piso; 0: en el piso; 1: en el pico; None si el post es antes de que exista el pool.
import csv, glob, json, math, os, time, urllib.request, datetime as dt
D = "datos/estudios/x"
UA = {"User-Agent": "desk-estudio/1.0", "Accept": "application/json"}

def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (401, 404): return None
            time.sleep(3 * (2 ** i) if e.code == 429 else 3)
        except Exception:
            time.sleep(3)
    return None

P = lambda s: dt.datetime.strptime(s, '%a %b %d %H:%M:%S %z %Y').timestamp()

def main():
    shard, n = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARDS", "1"))
    horas = int(os.environ.get("HORAS", "36"))
    pools = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t")}
    tw = {}
    for f in sorted(glob.glob(f"{D}/apify*.jsonl") + glob.glob(f"{D}/twapi*.jsonl") + glob.glob(f"{D}/getx*.jsonl")):
        for l in open(f):
            x = json.loads(l)
            if x["n"] > 0: tw[x["token"]] = x["tweets"]
    lim = time.time() - 178 * 86400  # GeckoTerminal gratis: velas de minuto solo ~6 meses atrás (401 si es más viejo)
    toks = sorted(t for t in tw if pools.get(t, {}).get("pool") and pools[t].get("creado") and float(pools[t]["creado"]) / 1000 > lim)
    mine = [t for k, t in enumerate(toks) if k % n == shard]
    out = f"{D}/cruce_{shard:02d}.jsonl"
    hechos = {json.loads(l)["token"] for l in open(out)} if os.path.exists(out) else set()
    f = open(out, "a")
    for k, t in enumerate(mine):
        if t in hechos: continue
        pool = pools[t]["pool"]; t0 = int(float(pools[t]["creado"])) // 1000; fin = t0 + horas * 3600
        velas, antes = [], fin + 60
        while antes > t0:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute"
                    f"?aggregate=1&limit=1000&currency=usd&token=base&before_timestamp={antes}")
            l = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            time.sleep(2.1)
            if not l: break
            velas += l; antes = min(c[0] for c in l)
            if len(l) < 1000: break
        velas = sorted({c[0]: c for c in velas if t0 - 60 <= c[0] <= fin}.values())
        rec = {"token": t, "velas": len(velas)}
        if len(velas) >= 5:
            imax = max(range(len(velas)), key=lambda i: velas[i][2])
            imin = min(range(imax + 1), key=lambda i: velas[i][3])
            pmin, pmax = velas[imin][3], velas[imax][2]
            rec.update(t_piso=velas[imin][0], t_pico=velas[imax][0], piso=pmin, pico=pmax, x=round(pmax / pmin, 2) if pmin else None)
            ts = [c[0] for c in velas]
            posts = []
            for w in tw[t]:
                if not w.get("t"): continue
                s = P(w["t"]); pos = None
                if s >= ts[0] and pmin and pmax > pmin:
                    j = max(i for i in range(len(ts)) if ts[i] <= s)
                    pc = velas[j][4]
                    pos = round((math.log(pc) - math.log(pmin)) / (math.log(pmax) - math.log(pmin)), 3) if pc > 0 else None
                    if s < velas[imin][0]: pos = min(pos, 0) if pos is not None else pos
                posts.append({"h": w["h"], "seg": w["seg"], "s": int(s), "pos": pos,
                              "min_vs_piso": round((s - velas[imin][0]) / 60, 1), "min_vs_pico": round((s - velas[imax][0]) / 60, 1)})
            rec["posts"] = posts
        f.write(json.dumps(rec) + "\n")
        if k % 10 == 0: f.flush(); print(f"cruce {k}/{len(mine)}", flush=True)
    f.close()

if __name__ == "__main__":
    main()
