"""29-nov (arreglo de medición): los dos websocket públicos (mainnet-beta y publicnode) cortan y se pierden trades de los
tokens X (sin A) y V (consenso A ya vendió). Al terminar cada turno se bajan de GeckoTerminal (gratis, sin clave) los últimos
~300 trades de cada pool de esos tokens con pocas filas nuestras. Se guardan aparte (trades_gt_*.tsv) con su origen; no se
mezclan con las filas de la escucha. Límite: GT da solo los últimos ~300 trades, en tokens muy activos no cubre todo el turno."""
import csv, glob, json, os, sys, time, urllib.request, collections, datetime as dt

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
POCAS = int(os.environ.get("TRADES_GT_POCAS", "20"))   # criterio: menos de 20 filas 'trade' nuestras = posible hueco


def f6(x):
    try: return f"{float(x):.6g}"
    except (TypeError, ValueError): return ""


def get(u):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "desk-escucha"}), timeout=25))
        except Exception as e:
            if "404" in str(e): return None
            time.sleep(15 if "429" in str(e) else 3)
    return "fallo"


def main():
    lim = time.time() - 9 * 3600
    for ruta in sorted(glob.glob("datos/escucha/ev_*.tsv")):
        # 29-nov: en el checkout todos los archivos tienen fecha de hoy -> se filtra por el día del nombre y la hora de cada fila
        dia = os.path.basename(ruta)[3:11]
        if dia < (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime("%Y%m%d"): continue
        out = ruta.replace("/ev_", "/trades_gt_")
        hechos = {r["clave"] for r in csv.DictReader(open(out), delimiter="\t")} if os.path.exists(out) else set()
        seg, n, dex = {}, collections.Counter(), {}
        for l in open(ruta, errors="replace"):
            c = l.rstrip("\n").split("\t")
            if len(c) < 7: continue
            if c[2] in ("X_inicio", "V_inicio"):
                try:
                    if float(c[0]) < lim: continue
                except ValueError: continue
                seg.setdefault(c[6], c[2]); dex[c[6]] = c[3]
            elif c[2] == "trade": n[c[6]] += 1
        cand = [k for k in seg if n[k] < POCAS and k not in hechos]
        pools = {}
        mints = [k for k in cand if dex.get(k) == "pf"]
        for i in range(0, len(mints), 30):   # curva pump.fun: la clave es el mint; el pool sale de DexScreener
            d = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mints[i:i + 30]))
            for p in d if isinstance(d, list) else []:
                if p["baseToken"]["address"] in mints and p.get("dexId") in ("pumpfun", "pumpswap"): pools.setdefault(p["baseToken"]["address"], p["pairAddress"])
            time.sleep(1)
        for k in cand:
            if dex.get(k) != "pf": pools[k] = k
        res = collections.Counter(); filas = []
        for k in cand:
            pool = pools.get(k)
            if not pool: res["sin_pool"] += 1; continue
            d = get(f"{GT}/pools/{pool}/trades")
            time.sleep(2.2)
            if d == "fallo": res["gt_fallo"] += 1; continue
            tr = (d or {}).get("data") or []
            res["con_trades_gt" if tr else "sin_trades_gt"] += 1
            if tr and n[k] == 0: res["hueco_total"] += 1   # GT tiene trades y la escucha ninguno
            for x in tr:
                a = x["attributes"]
                filas.append([k, pool, seg[k], n[k], a.get("block_timestamp"), a.get("kind"), f6(a.get("price_to_in_currency_token") if a.get("kind") == "buy" else a.get("price_from_in_currency_token")),
                              f6(a.get("price_to_in_usd") if a.get("kind") == "buy" else a.get("price_from_in_usd")), f6(a.get("volume_in_usd")), a.get("tx_from_address"), a.get("tx_hash")])
        if not seg: continue
        nuevo = not os.path.exists(out)
        with open(out, "a", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            if nuevo: w.writerow(["clave", "pool", "tipo_seguimiento", "filas_escucha", "block_ts", "kind", "precio_token_sol", "precio_usd", "vol_usd", "billetera", "tx"])
            w.writerows(filas)
        print(f"trades GT {os.path.basename(ruta)}: seguidos X/V {len(seg)}, con <{POCAS} filas nuestras {len(cand)}, {dict(res)}, filas GT {len(filas)}")


if __name__ == "__main__":
    main()
