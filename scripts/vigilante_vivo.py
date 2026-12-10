"""Vigilante en vivo Solana (Fran OK 10-dic 14:42 UTC, tarjeta "Sí, armarlo hoy"). Paper, SOLO REGISTRA.

Cada minuto:
  - descubre pools PumpSwap nuevos (GT new_pools, más una siembra con los PumpSwap activos de <6 h);
  - toma foto de todos los pools seguidos (GT pools/multi, 30 por llamada): MC (fdv), reserva, volumen y
    compras/ventas/compradores/vendedores de 5 min;
  - cuando un pool pasa 30k de MC empieza a grabar sus trades (GT trades, últimos 300, con billetera)
    durante 60 min, cada 2 min, sin repetir firmas.
No compra ni cambia ninguna regla. Salida: datos/estudios/vig_vivo/AAAA-MM-DD_TURNO_{fotos,trades}.jsonl.gz
"""
import gzip, json, os, time, urllib.request, urllib.error

G = "https://api.geckoterminal.com/api/v2"
MIN = float(os.environ.get("MINUTOS", "60"))
TURNO = os.environ.get("TURNO", "a")
DIR = "datos/estudios/vig_vivo"
EDAD_MAX = 6 * 3600          # seguir pools PumpSwap de hasta 6 h
ZONA = 30000                 # desde aquí grabar trades
GRABA = 3600                 # 60 min de trades por token
CADA_TRADES = 120
LLAMADAS_MIN = 26            # tope GT gratis ~30/min

os.makedirs(DIR, exist_ok=True)
dia = time.strftime("%Y-%m-%d", time.gmtime())
f_fotos = gzip.open(f"{DIR}/{dia}_{TURNO}_fotos.jsonl.gz", "at")
f_trades = gzip.open(f"{DIR}/{dia}_{TURNO}_trades.jsonl.gz", "at")
llamadas = []


def gt(path):
    for intento in range(4):
        ahora = time.time()
        while len([t for t in llamadas if t > ahora - 60]) >= LLAMADAS_MIN:
            time.sleep(1); ahora = time.time()
        llamadas.append(ahora)
        try:
            req = urllib.request.Request(G + path, headers={"Accept": "application/json", "User-Agent": "desk-vigilante"})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(10 * (intento + 1)); continue
            if e.code == 404: return None
            time.sleep(3)
        except Exception:
            time.sleep(3)
    return None


def ts_iso(s):
    try: return int(time.mktime(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone)
    except Exception: return 0


pools = {}      # addr -> {cre, tok, sym, zona_desde, firmas:set, ult_trades}
stats = dict(fotos=0, trades=0, descubiertos=0, en_zona=0, fallos=0)


def agregar(d):
    a = d["attributes"]; rel = d.get("relationships", {})
    if rel.get("dex", {}).get("data", {}).get("id") != "pumpswap": return
    cre = ts_iso(a.get("pool_created_at") or "")
    if not cre or time.time() - cre > EDAD_MAX or a["address"] in pools: return
    tok = rel.get("base_token", {}).get("data", {}).get("id", "").replace("solana_", "")
    pools[a["address"]] = dict(cre=cre, tok=tok, sym=a.get("name", "").split(" / ")[0], zona_desde=None, firmas=set(), ult_trades=0)
    stats["descubiertos"] += 1


def sembrar():
    for p in (1, 2, 3):
        j = gt(f"/networks/solana/dexes/pumpswap/pools?sort=h24_tx_count_desc&page={p}")
        for d in (j or {}).get("data", []): agregar(d)


def foto():
    ahora = int(time.time())
    for k in [k for k, v in pools.items() if ahora - v["cre"] > EDAD_MAX and not (v["zona_desde"] and ahora - v["zona_desde"] < GRABA)]:
        del pools[k]
    ads = list(pools)
    for i in range(0, len(ads), 30):
        j = gt("/networks/solana/pools/multi/" + ",".join(ads[i:i + 30]))
        if not j: stats["fallos"] += 1; continue
        for d in j.get("data", []):
            a = d["attributes"]; p = pools.get(a["address"])
            if not p: continue
            tx = a.get("transactions", {}).get("m5", {}); vol = a.get("volume_usd", {})
            mc = float(a.get("fdv_usd") or 0)
            f_fotos.write(json.dumps(dict(t=ahora, pool=a["address"], tok=p["tok"], sym=p["sym"], cre=p["cre"], mc=mc,
                price=a.get("base_token_price_usd"), liq=a.get("reserve_in_usd"), v5=vol.get("m5"), v15=vol.get("m15"),
                b5=tx.get("buys"), s5=tx.get("sells"), cb5=tx.get("buyers"), vs5=tx.get("sellers"))) + "\n")
            stats["fotos"] += 1
            if "mc0" not in p: p["mc0"] = mc
            # solo los que vimos por debajo de 150k (los que ya venían grandes no son el objetivo 50k)
            if mc >= ZONA and not p["zona_desde"] and p["mc0"] < 150000:
                p["zona_desde"] = ahora; stats["en_zona"] += 1
                print(f"{time.strftime('%H:%M', time.gmtime(ahora))} zona {p['sym']} {p['tok']} MC {mc:,.0f}", flush=True)


def trades():
    ahora = int(time.time())
    for addr, p in pools.items():
        if not p["zona_desde"] or ahora - p["zona_desde"] > GRABA or ahora - p["ult_trades"] < CADA_TRADES: continue
        j = gt(f"/networks/solana/pools/{addr}/trades")
        p["ult_trades"] = ahora
        if not j: stats["fallos"] += 1; continue
        for d in j.get("data", []):
            a = d["attributes"]
            if a["tx_hash"] in p["firmas"]: continue
            p["firmas"].add(a["tx_hash"])
            f_trades.write(json.dumps(dict(pool=addr, tok=p["tok"], t=ts_iso(a["block_timestamp"]), w=a["tx_from_address"],
                k=a["kind"], usd=float(a.get("volume_in_usd") or 0), sig=a["tx_hash"])) + "\n")
            stats["trades"] += 1


FIN = time.time() + MIN * 60
sembrar(); ult_siembra = time.time()
while time.time() < FIN:
    t0 = time.time()
    for p in (1, 2):
        j = gt(f"/networks/solana/new_pools?page={p}")
        for d in (j or {}).get("data", []): agregar(d)
    if time.time() - ult_siembra > 600: sembrar(); ult_siembra = time.time()
    foto(); trades()
    f_fotos.flush(); f_trades.flush()
    time.sleep(max(0, 60 - (time.time() - t0)))

f_fotos.close(); f_trades.close()
res = dict(turno=TURNO, dia=dia, fin=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), seguidos=len(pools), **stats)
print(json.dumps(res))
with open(f"{DIR}/turnos.jsonl", "a") as f: f.write(json.dumps(res) + "\n")
if stats["fotos"] == 0: raise SystemExit("vigilante vivo: 0 fotos")
