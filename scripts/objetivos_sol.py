"""TOKEN OBJETIVOS Solana (Fran 31-dic 09:54 Col): todo token pump.fun nacido desde 30-oct que llegó a >=100k de MC.
Todo token pump.fun que pasa ~70-90k tiene que graduarse (migración a PumpSwap), así que se parte de TODAS las migraciones.
FASE lista: firmas de la cuenta de migración desde ahora hasta DESDE (o hasta la última ya guardada) -> objetivos/sol_firmas.jsonl.gz
FASE max (SHARD/NSHARDS): por firma -> getTransaction -> mint; DexScreener (30 por llamada) -> pool PumpSwap y hora de creación;
GT velas de 1 h (1000 h desde el nacimiento) -> MC máx (precio x 1e9) y hora en que cruzó 100k/150k/250k/300k. Solo lectura, RPC público, sin claves."""
import json, gzip, os, time, urllib.request, urllib.error, glob
D = "datos/estudios/objetivos"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
DESDE = int(os.environ.get("DESDE", 1793336400))  # 30-oct-2026 00:00 Colombia (05:00 UTC)
RPCS = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
NIV = [100e3, 150e3, 250e3, 300e3]
def rpc(m, params, n=8):
    for i in range(n):
        u = RPCS[i % len(RPCS)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
        except Exception as e: pass
        time.sleep(2 * (i + 1))
    return None
def txs(sigs):
    """31-dic 16:40: lote de getTransaction en UNA llamada (JSON-RPC por lotes), publicnode primero; si falla, de a una."""
    body = [{"jsonrpc": "2.0", "id": i, "method": "getTransaction", "params": [s, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]} for i, s in enumerate(sigs)]
    for u in ("https://solana-rpc.publicnode.com", "https://api.mainnet-beta.solana.com"):
        for k in range(3):
            try:
                q = urllib.request.Request(u, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
                r = json.load(urllib.request.urlopen(q, timeout=60))
                if isinstance(r, list):
                    out = {x["id"]: x.get("result") for x in r}
                    if sum(1 for v in out.values() if v) >= len(sigs) * 0.5: return [out.get(i) for i in range(len(sigs))]
            except Exception: pass
            time.sleep(2 + 3 * k)
    return [rpc("getTransaction", [s, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}], 4) for s in sigs]
ESTAD = {"gt429": 0, "tok": 0}
def get(u, n=6):
    for i in range(n):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code in (404, 401, 400): return None
            ESTAD["gt429"] += 1; time.sleep(4 * (i + 1))
        except Exception: time.sleep(4)
    return None
if FASE == "lista":
    cuenta = json.load(open("datos/estudios/mig180/cuenta.json"))["cuenta"]
    F = f"{D}/sol_firmas.jsonl.gz"; viejas = []
    if os.path.exists(F): viejas = [json.loads(l) for l in gzip.open(F, "rt")]
    tope = max((x["t"] for x in viejas), default=DESDE)  # solo hace falta lo nuevo
    nuevas = []; antes = None
    while time.time() < FIN:
        p = {"limit": 1000}
        if antes: p["before"] = antes
        r = rpc("getSignaturesForAddress", [cuenta, p]); time.sleep(1.2)
        if not r: break
        for x in r:
            if x.get("err") is None and x.get("blockTime") and x["blockTime"] > tope: nuevas.append({"sig": x["signature"], "t": x["blockTime"]})
        antes = r[-1]["signature"]; ult = r[-1].get("blockTime") or 0
        print("firmas nuevas", len(nuevas), "hasta", time.strftime("%Y-%m-%d %H:%M", time.gmtime(ult)), flush=True)
        if ult <= tope or len(r) < 1000: break
    todas = {x["sig"]: x for x in viejas + nuevas}
    with gzip.open(F, "wt") as f:
        for x in sorted(todas.values(), key=lambda z: z["t"]): f.write(json.dumps(x) + "\n")
    print("total firmas", len(todas))
elif FASE == "max":
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); OUT = f"{D}/sol_max_{SH:02d}.jsonl"
    hecho = set()
    # 1-ene (Fran: re-chequeo diario): los migrados de los últimos RECHEQUEO_DIAS se vuelven a leer si su última lectura tiene >20 h,
    # para que un token que cruza un tramo días después de nacer aparezca. La tabla se queda con la lectura más reciente por token.
    RCH = float(os.environ.get("RECHEQUEO_DIAS", 0)) * 86400; AHORA = time.time(); ult_chk = {}
    for fx in glob.glob(f"{D}/sol_max_*.jsonl"):
        for l in open(fx):
            try:
                x = json.loads(l)
                if RCH and x.get("mig_ts", 0) >= AHORA - RCH:
                    ult_chk[x["sig"]] = max(ult_chk.get(x["sig"], 0), x.get("chk_ts", x.get("mig_ts", 0)))
                else: hecho.add(x["sig"])
            except Exception: pass
    hecho |= {s for s, c in ult_chk.items() if c >= AHORA - 72000}
    F = [json.loads(l) for l in gzip.open(f"{D}/sol_firmas.jsonl.gz", "rt")]
    F = [x for x in F if x["t"] >= DESDE][SH::NS]
    F = [x for x in F if x["sig"] not in hecho]
    F.sort(key=lambda z: -z["t"])   # 31-dic 16:40: más recientes primero (entrega por días hacia atrás)
    print("shard", SH, "pendientes", len(F), flush=True)
    f = open(OUT, "a"); G = "https://api.geckoterminal.com/api/v2/networks/solana"
    while F and time.time() < FIN:
        lote, F = F[:30], F[30:]; mints = {}
        TT = txs([x["sig"] for x in lote])
        for x, t in zip(lote, TT):
            if not t: f.write(json.dumps({"sig": x["sig"], "err": "sin_tx"}) + "\n"); continue
            logs = " ".join(t.get("meta", {}).get("logMessages") or [])
            ms = {b["mint"] for b in (t.get("meta", {}).get("postTokenBalances") or []) if b["mint"].endswith("pump")}
            if ("igrate" not in logs) or not ms: f.write(json.dumps({"sig": x["sig"], "err": "no_migracion"}) + "\n"); continue
            mints[x["sig"]] = (sorted(ms)[0], x["t"])
        if not mints: continue
        ds = {}
        d = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(m for m, _ in mints.values())); time.sleep(0.4)
        for p in d or []:
            a = p["baseToken"]["address"]; e = ds.setdefault(a, {"nac": None, "pool": None, "liq": -1, "sym": p["baseToken"].get("symbol")})
            c = p.get("pairCreatedAt")
            if c and (e["nac"] is None or c / 1000 < e["nac"]): e["nac"] = c / 1000
            if p.get("dexId") != "pumpfun" and ((p.get("liquidity") or {}).get("usd") or 0) > e["liq"]: e["pool"], e["liq"] = p["pairAddress"], (p.get("liquidity") or {}).get("usd") or 0
        for sig, (m, tm) in mints.items():
            e = ds.get(m) or {}; pool = e.get("pool"); nac = e.get("nac") or tm
            row = {"sig": sig, "mint": m, "sym": e.get("sym"), "mig_ts": tm, "chk_ts": int(time.time()), "nac_ts": nac, "pool": pool, "max_mc": None, "cruces": {}}
            if not pool:
                r = get(f"{G}/tokens/{m}/pools?page=1"); time.sleep(2.1)
                P = [(q["attributes"]["address"], ((q.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")) for q in (r or {}).get("data") or []]
                P = [q for q in P if q[1] and q[1] != "pump-fun"]
                pool = P[0][0] if P else None; row["pool"] = pool; row["sin_ds"] = True
            if pool:
                r = get(f"{G}/pools/{pool}/ohlcv/hour?aggregate=1&limit=1000&currency=usd&token={m}&before_timestamp={min(int(tm) + 1000 * 3600, int(time.time()))}"); time.sleep(2.1)
                v = sorted(((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))
                if v:
                    row["max_mc"] = round(max(x[2] for x in v) * 1e9); row["max_mc_cierre"] = round(max(x[4] for x in v) * 1e9); row["velas"] = len(v)
                    for n in NIV:
                        k = next((x[0] for x in v if x[2] * 1e9 >= n), None)
                        if k: row["cruces"][str(int(n))] = k
                        k2 = next((x[0] for x in v if x[4] * 1e9 >= n), None)
                        if k2: row.setdefault("cruces_cierre", {})[str(int(n))] = k2
            f.write(json.dumps(row) + "\n"); f.flush(); ESTAD["tok"] += 1
    f.close(); print("shard", SH, "quedan", len(F), ESTAD)
