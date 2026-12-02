# Estudio creadores (Fran 2-dic): del historial de un año (vector_profundo) identificar los tokens
# que alcanzaron MC máximo >=500k / 1M / 10M y sus creadores. Solo estudio, sin reglas.
# Fases (env FASE): pools (DexScreener), ath (GeckoTerminal velas diarias, por shard), creador (RugCheck).
import csv, json, os, sys, time, urllib.request, urllib.error

D = "datos/estudios/creadores"
os.makedirs(D, exist_ok=True)
UA = {"User-Agent": "desk-estudio/1.0", "Accept": "application/json"}


def get(url, tries=5, espera=2.0):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(espera * (2 ** i) if e.code == 429 else espera)
        except Exception:
            time.sleep(espera)
    return None


def tokens_anio():
    s = set()
    for r in csv.DictReader(open("datos/vector_profundo.tsv"), delimiter="\t"):
        if r["token"]:
            s.add(r["token"])
    return sorted(s)


def fase_pools():
    out = f"{D}/pools.tsv"
    hechos = set()
    if os.path.exists(out):
        hechos = {r["token"] for r in csv.DictReader(open(out), delimiter="\t")}
    toks = [t for t in tokens_anio() if t not in hechos]
    print("pools: pendientes", len(toks), "hechos", len(hechos))
    nuevo = not os.path.exists(out)
    f = open(out, "a", newline="")
    w = csv.writer(f, delimiter="\t")
    if nuevo:
        w.writerow(["token", "sym", "pool", "dex", "creado", "precio", "fdv", "mc", "liq", "supply"])
    t0 = time.time()
    for i in range(0, len(toks), 30):
        lote = toks[i:i + 30]
        d = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(lote)) or []
        mejor = {}
        for p in d:
            t = (p.get("baseToken") or {}).get("address")
            if t not in lote:
                continue
            liq = (p.get("liquidity") or {}).get("usd") or 0
            if t not in mejor or liq > mejor[t][0]:
                mejor[t] = (liq, p)
        for t in lote:
            if t in mejor:
                liq, p = mejor[t]
                pu = float(p.get("priceUsd") or 0)
                fdv = p.get("fdv") or 0
                sup = fdv / pu if pu else ""
                w.writerow([t, (p.get("baseToken") or {}).get("symbol", ""), p.get("pairAddress"), p.get("dexId"),
                            p.get("pairCreatedAt", ""), pu, fdv, p.get("marketCap", ""), liq, sup])
            else:
                w.writerow([t, "", "", "", "", "", "", "", "", ""])
        if (i // 30) % 100 == 0:
            f.flush()
            print(f"pools {i + len(lote)}/{len(toks)} {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.22)
    f.close()


def fase_ath():
    shard, n = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARDS", "1"))
    limite = time.time() + float(os.environ.get("SEGUNDOS", "19000"))
    rows = [r for r in csv.DictReader(open(f"{D}/pools.tsv"), delimiter="\t") if r["pool"]]
    rows.sort(key=lambda r: r["token"])
    mine = [r for k, r in enumerate(rows) if k % n == shard]
    out = f"{D}/ath_{shard:02d}.tsv"
    hechos = set()
    if os.path.exists(out):
        hechos = {r["token"] for r in csv.DictReader(open(out), delimiter="\t")}
    mine = [r for r in mine if r["token"] not in hechos]
    print(f"ath shard {shard}/{n}: pendientes {len(mine)}")
    nuevo = not os.path.exists(out)
    f = open(out, "a", newline="")
    w = csv.writer(f, delimiter="\t")
    if nuevo:
        w.writerow(["token", "pool", "max_precio", "max_dia", "dias", "supply", "mc_max"])
    for k, r in enumerate(mine):
        if time.time() > limite:
            print("ath: tiempo agotado, se retoma en otra corrida")
            break
        d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{r['pool']}/ohlcv/day"
                f"?limit=1000&currency=usd&token=base", espera=3.0)
        lista = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        if lista:
            mx = max(lista, key=lambda c: c[2])
            sup = float(r["supply"]) if r["supply"] else 0
            w.writerow([r["token"], r["pool"], mx[2], mx[0], len(lista), sup, round(mx[2] * sup, 0) if sup else ""])
        else:
            w.writerow([r["token"], r["pool"], "", "", 0, r["supply"], ""])
        if k % 50 == 0:
            f.flush()
            print(f"ath {k}/{len(mine)}", flush=True)
        time.sleep(2.1)
    f.close()


def fase_creador():
    import glob
    umbral = float(os.environ.get("UMBRAL", "500000"))
    ath = []
    for p in glob.glob(f"{D}/ath_*.tsv"):
        ath += [r for r in csv.DictReader(open(p), delimiter="\t") if r["mc_max"] and float(r["mc_max"]) >= umbral]
    out = f"{D}/creadores.tsv"
    hechos = set()
    if os.path.exists(out):
        hechos = {r["token"] for r in csv.DictReader(open(out), delimiter="\t")}
    ath = [r for r in ath if r["token"] not in hechos]
    print("creador: pendientes", len(ath))
    nuevo = not os.path.exists(out)
    f = open(out, "a", newline="")
    w = csv.writer(f, delimiter="\t")
    if nuevo:
        w.writerow(["token", "mc_max", "creador", "n_tokens_creador", "tokens_creador"])
    for k, r in enumerate(ath):
        d = get(f"https://api.rugcheck.xyz/v1/tokens/{r['token']}/report", espera=2.0) or {}
        ct = d.get("creatorTokens") or []
        tc = ",".join(f"{x.get('mint')}:{x.get('marketCap', '')}:{x.get('createdAt', '')}" for x in ct[:200])
        w.writerow([r["token"], r["mc_max"], d.get("creator") or "", len(ct), tc])
        if k % 25 == 0:
            f.flush()
            print(f"creador {k}/{len(ath)}", flush=True)
        time.sleep(1.2)
    f.close()


def fase_horas():
    # 2-dic (Fran): velas 1 h de pump >=1M y muestra igual de pump <500k con pool, para patrón previo a la subida
    import glob, random
    shard, n = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARDS", "1"))
    ath = [x for p in glob.glob(f"{D}/ath_*.tsv") for x in csv.DictReader(open(p), delimiter="\t") if x["mc_max"]]
    gan = [x for x in ath if x["token"].endswith("pump") and float(x["mc_max"]) >= 1e6]
    per = [x for x in ath if x["token"].endswith("pump") and float(x["mc_max"]) < 5e5]
    random.seed(7)
    per = random.sample(per, min(len(per), len(gan)))
    sel = sorted([("G", x) for x in gan] + [("P", x) for x in per], key=lambda z: z[1]["token"])
    mine = [z for k, z in enumerate(sel) if k % n == shard]
    out = f"{D}/horas_{shard:02d}.jsonl"
    hechos = set()
    if os.path.exists(out):
        hechos = {json.loads(l)["token"] for l in open(out)}
    f = open(out, "a")
    for k, (g, x) in enumerate(mine):
        if x["token"] in hechos:
            continue
        velas = []
        antes = ""
        for _ in range(2):
            url = (f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{x['pool']}/ohlcv/hour"
                   f"?aggregate=1&limit=1000&currency=usd&token=base" + (f"&before_timestamp={antes}" if antes else ""))
            d = get(url, espera=3.0)
            l = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            velas += l
            time.sleep(2.1)
            if len(l) < 1000:
                break
            antes = min(c[0] for c in l)
        f.write(json.dumps({"token": x["token"], "grupo": g, "mc_max": x["mc_max"], "supply": x["supply"], "velas": velas}) + "\n")
        if k % 20 == 0:
            f.flush()
            print(f"horas {k}/{len(mine)}", flush=True)
    f.close()


if __name__ == "__main__":
    {"pools": fase_pools, "ath": fase_ath, "creador": fase_creador, "horas": fase_horas}[os.environ.get("FASE", sys.argv[1] if len(sys.argv) > 1 else "pools")]()
