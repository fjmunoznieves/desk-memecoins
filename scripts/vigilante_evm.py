"""Vigilante cada minuto BSC + Robinhood (Fran 23-dic 11:53 UTC: "los tokens corren cada minuto y el escaneo es cada hora").
Paper, SOLO REGISTRA; no compra ni cambia ninguna regla.

Cada minuto:
  - descubre pools nuevos en BSC y Robinhood (GT new_pools, páginas 1-2 de cada red), anota cuánto tardamos en verlos;
  - toma foto de todos los pools seguidos de menos de 2 h (GT pools/multi, 30 por llamada): MC, precio, liquidez,
    volumen y compras/ventas/compradores/vendedores de 5 min.
Pools que a los 10 min tienen <1.000 USD de liquidez dejan de seguirse (muertos), quedan en el registro.
Salida: datos/estudios/vig_evm/AAAA-MM-DD_TURNO_fotos.jsonl.gz y turnos.jsonl
"""
import gzip, json, os, time, urllib.request, urllib.error

G = "https://api.geckoterminal.com/api/v2"
MIN = float(os.environ.get("MINUTOS", "60"))
TURNO = os.environ.get("TURNO", "a")
DIR = "datos/estudios/vig_evm"
REDES = ("bsc", "robinhood")
EDAD_MAX = 2 * 3600
LLAMADAS_MIN = 27            # tope GT gratis ~30/min

os.makedirs(DIR, exist_ok=True)
dia = time.strftime("%Y-%m-%d", time.gmtime())
f_fotos = gzip.open(f"{DIR}/{dia}_{TURNO}_fotos.jsonl.gz", "at")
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


pools = {}   # (red, addr) -> dict
stats = dict(fotos=0, descubiertos=0, muertos=0, fallos=0, bsc=0, robinhood=0, atraso_med=0.0)
atrasos = []


def agregar(red, d):
    a = d["attributes"]; rel = d.get("relationships", {})
    cre = ts_iso(a.get("pool_created_at") or "")
    k = (red, a["address"])
    if not cre or time.time() - cre > EDAD_MAX or k in pools: return
    tok = rel.get("base_token", {}).get("data", {}).get("id", "").split("_", 1)[-1]
    dex = rel.get("dex", {}).get("data", {}).get("id", "")
    visto = int(time.time())
    pools[k] = dict(cre=cre, tok=tok, sym=a.get("name", "").split(" / ")[0], dex=dex, visto=visto)
    stats["descubiertos"] += 1; stats[red] += 1; atrasos.append(visto - cre)


def foto():
    ahora = int(time.time())
    for k in [k for k, v in pools.items() if ahora - v["cre"] > EDAD_MAX]:
        del pools[k]
    for red in REDES:
        ads = [a for (r, a) in pools if r == red]
        for i in range(0, len(ads), 30):
            j = gt(f"/networks/{red}/pools/multi/" + ",".join(ads[i:i + 30]))
            if not j: stats["fallos"] += 1; continue
            for d in j.get("data", []):
                a = d["attributes"]; p = pools.get((red, a["address"]))
                if not p: continue
                tx = a.get("transactions", {}).get("m5", {}); vol = a.get("volume_usd", {})
                mc = float(a.get("market_cap_usd") or a.get("fdv_usd") or 0)
                liq = float(a.get("reserve_in_usd") or 0)
                f_fotos.write(json.dumps(dict(t=ahora, red=red, pool=a["address"], tok=p["tok"], sym=p["sym"], dex=p["dex"],
                    cre=p["cre"], visto=p["visto"], mc=mc, fdv=a.get("fdv_usd"), price=a.get("base_token_price_usd"), liq=liq,
                    v5=vol.get("m5"), v1h=vol.get("h1"), b5=tx.get("buys"), s5=tx.get("sells"), cb5=tx.get("buyers"),
                    vs5=tx.get("sellers"))) + "\n")
                stats["fotos"] += 1
                if ahora - p["cre"] > 600 and liq < 1000:
                    del pools[(red, a["address"])]; stats["muertos"] += 1


FIN = time.time() + MIN * 60
while time.time() < FIN:
    t0 = time.time()
    for red in REDES:
        for p in (1, 2):
            j = gt(f"/networks/{red}/new_pools?page={p}&include=dex,base_token")
            for d in (j or {}).get("data", []): agregar(red, d)
    foto()
    f_fotos.flush()
    if int(t0) % 600 < 60:
        print(time.strftime('%H:%M', time.gmtime()), "seguidos", len(pools), json.dumps(stats), flush=True)
    time.sleep(max(0, 60 - (time.time() - t0)))

f_fotos.close()
if atrasos:
    atrasos.sort(); stats["atraso_med"] = atrasos[len(atrasos) // 2]
res = dict(turno=TURNO, dia=dia, fin=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), seguidos=len(pools), **stats)
print(json.dumps(res))
with open(f"{DIR}/turnos.jsonl", "a") as f: f.write(json.dumps(res) + "\n")
if stats["fotos"] == 0: raise SystemExit("vigilante evm: 0 fotos")
