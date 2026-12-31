"""Grabador por minuto BSC + Robinhood (Fran OK 8-dic 16:14 UTC "si a todo": grabador por minuto para BSC y Robinhood; paper, gratis).
Motivo (revisión 8-dic): todo el estudio de "quién compra" se hizo en Solana; BSC y Robinhood, las redes positivas del frente W, no tenían
datos de compradores. Fuente gratis sin clave: GeckoTerminal /pools/{pool}/trades (últimos 300 trades: billetera tx_from, compra/venta,
USD, bloque, hora). No usa RPC ni claves. Universo: tokens BSC y Robinhood vistos por el escaneo (universo_escaneos + universo_ligero de
main, se relee cada 15 min) en las últimas 6 h, edad <= 48 h y MC 10k-10M (criterio: cubre la población del frente W). Pool = el de más
reserva en GT (se guarda una vez). Ritmo: <= 26 llamadas/min a GT; cada pool se relee cuando le toca (más seguido si tuvo muchos trades).
Salida: datos/estudios/evm_min/AAAA-MM-DD/HH_<turno>.jsonl.gz (un trade por línea, sin duplicados por tx+log) y turnos/<...>.json resumen."""
import os, time, json, gzip, csv, io, subprocess, urllib.request, collections, datetime as dt
MIN = float(os.environ.get("MINUTOS", 60)); TURNO = os.environ.get("TURNO", "a")
FIN = time.time() + MIN * 60; RPM = 26
H = dt.datetime.now(dt.UTC); OUTD = f"datos/estudios/evm_min/{H:%Y-%m-%d}"; os.makedirs(OUTD, exist_ok=True); os.makedirs("datos/estudios/evm_min/turnos", exist_ok=True)
OUT = f"{OUTD}/{H:%H}_{TURNO}.jsonl.gz"
NET = {"bsc": "bsc", "robinhood": "robinhood"}
llam = collections.deque(); est = collections.Counter()
def get(u):
    while len(llam) >= RPM and time.time() - llam[0] < 60: time.sleep(0.5)
    while llam and time.time() - llam[0] >= 60: llam.popleft()
    llam.append(time.time())
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            est[f"http{e.code}"] += 1
            if e.code == 429: time.sleep(20 * (i + 1)); continue
            if e.code == 404: return None
        except Exception: est["err"] += 1; time.sleep(5)
    return None
def universo():
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "main"], check=False)
    T = {}
    for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        txt = subprocess.run(["git", "show", f"FETCH_HEAD:{f}"], capture_output=True, text=True).stdout or (open(f).read() if os.path.exists(f) else "")
        for r in csv.DictReader(io.StringIO(txt), delimiter="\t"):
            try:
                if r["cadena"] not in NET or not r["ts"].isdigit() or time.time() - int(r["ts"]) > 6 * 3600: continue
                if float(r["edad_h"] or 99) > 48 or not 1e4 <= float(r["mc"] or 0) <= 1e7: continue
            except (ValueError, KeyError): continue
            T[(r["cadena"], r["token"].lower())] = r["sym"]
    return T
POOL = {}; ULT = {}; VISTO = set(); n_tr = collections.Counter(); prox = {}
fo = gzip.open(OUT, "at")
t_uni = 0; U = {}
while time.time() < FIN:
    if time.time() - t_uni > 900:
        U = universo(); t_uni = time.time(); est["universo"] = len(U)
    for (c, tok), sym in list(U.items()):
        if time.time() >= FIN: break
        if (c, tok) not in POOL:
            g = get(f"https://api.geckoterminal.com/api/v2/networks/{NET[c]}/tokens/{tok}/pools?page=1") or {}
            ps = sorted(g.get("data", []), key=lambda p: -float(p["attributes"].get("reserve_in_usd") or 0))
            POOL[(c, tok)] = ps[0]["attributes"]["address"] if ps else None
        pool = POOL[(c, tok)]
        if not pool or time.time() < prox.get(pool, 0): continue
        g = get(f"https://api.geckoterminal.com/api/v2/networks/{NET[c]}/pools/{pool}/trades") or {}
        nuevos = 0
        for x in g.get("data", []):
            a = x["attributes"]; k = x["id"]
            if k in VISTO: continue
            VISTO.add(k); nuevos += 1
            fo.write(json.dumps({"cadena": c, "token": tok, "sym": sym, "pool": pool, "id": k, "tx": a.get("tx_hash"), "bloque": a.get("block_number"),
                                 "t": a.get("block_timestamp"), "billetera": a.get("tx_from_address"), "tipo": a.get("kind"), "usd": a.get("volume_in_usd"),
                                 "precio_usd": a.get("price_to_in_usd") if a.get("kind") == "buy" else a.get("price_from_in_usd"),
                                 "cant_desde": a.get("from_token_amount"), "cant_hacia": a.get("to_token_amount")}, ensure_ascii=False) + "\n")
        n_tr[c] += nuevos
        # 300 trades por consulta: si llegaron muchos nuevos, volver antes para no perder trades
        prox[pool] = time.time() + (60 if nuevos >= 200 else 150 if nuevos >= 50 else 300)
    fo.flush(); time.sleep(2)
fo.close()
res = {"turno": TURNO, "inicio": H.strftime("%Y-%m-%d %H:%M"), "minutos": MIN, "tokens_universo": est["universo"], "pools": sum(1 for v in POOL.values() if v),
       "trades": dict(n_tr), "estado_http": {k: v for k, v in est.items() if k != "universo"}}
json.dump(res, open(f"datos/estudios/evm_min/turnos/{H:%Y-%m-%d_%H%M}_{TURNO}.json", "w")); print(json.dumps(res, ensure_ascii=False))
