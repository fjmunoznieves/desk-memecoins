"""Universo BSC de 180 días SIN SESGO (21-dic, Fran: "patrón con el histórico de 180 días, que no sean estafa"; el de Solana es mig180).
Fases (FASE):
  lista  = eventos PairCreated de la fábrica PancakeSwap V2 contra WBNB en los últimos DIAS días (RPC públicos, eth_getLogs por tramos).
  muestra= sorteo al azar de POR_DIA pares por día (semilla 11), sin mirar el resultado.
  velas  = GeckoTerminal: velas 1 min (1000) desde la creación del par + 5 min (300) después, del MISMO par. Por shards.
Solo lectura, sin claves. Salida datos/estudios/bsc180/."""
import json, gzip, os, time, random, urllib.request, urllib.error, collections, glob
D = "datos/estudios/bsc180"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
DIAS = int(os.environ.get("DIAS", 178)); POR_DIA = int(os.environ.get("POR_DIA", 50))
FAB = "0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73"; TOPIC = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
RPCS = ["https://bsc-rpc.publicnode.com", "https://bsc.drpc.org", "https://binance.llamarpc.com", "https://rpc.ankr.com/bsc", "https://bsc-dataseed.bnbchain.org"]
malos = collections.Counter()
def rpc(m, params, tries=8):
    for i in range(tries):
        L = sorted(RPCS, key=lambda u: malos[u]); u = L[i % len(L)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
            malos[u] += 1; print("rpc error", u, str(r.get("error"))[:160], flush=True)
        except Exception as e: malos[u] += 1; print("rpc fallo", u, str(e)[:100], flush=True)
        time.sleep(1 + i)
    return None
def bloque_ts(b): r = rpc("eth_getBlockByNumber", [hex(b), False]); return int(r["timestamp"], 16) if r else None
if FASE == "lista":
    ult = int(rpc("eth_blockNumber", []), 16); tult = bloque_ts(ult); corte = tult - DIAS * 86400
    lo, hi = max(1, ult - int(DIAS * 86400 / 0.4)), ult   # binaria: primer bloque con ts >= corte
    while hi - lo > 1000:
        mid = (lo + hi) // 2; t = bloque_ts(mid)
        if t is None: break
        lo, hi = (mid, hi) if t < corte else (lo, mid)
    ini = lo; print("bloques", ini, "->", ult, flush=True)
    est = f"{D}/lista_estado.json"; st_ = json.load(open(est)) if os.path.exists(est) else {"b": ini, "paso": 5000}
    out = gzip.open(f"{D}/pares.jsonl.gz", "at"); b = st_["b"]; paso = st_["paso"]; n = 0
    while b <= ult and time.time() < FIN:
        r = rpc("eth_getLogs", [{"address": FAB, "topics": [TOPIC], "fromBlock": hex(b), "toBlock": hex(min(ult, b + paso - 1))}], tries=4)
        if r is None:
            paso = max(200, paso // 2); continue
        for x in r:
            t0 = "0x" + x["topics"][1][-40:]; t1 = "0x" + x["topics"][2][-40:]; par = "0x" + x["data"][26:66]
            if WBNB not in (t0.lower(), t1.lower()): continue
            tok = t1 if t0.lower() == WBNB else t0
            out.write(json.dumps({"tok": tok, "par": par, "bloque": int(x["blockNumber"], 16)}) + "\n"); n += 1
        b += paso
        if len(r) < 2000 and paso < 20000: paso = int(paso * 1.3)
        json.dump({"b": b, "paso": paso, "ult": ult, "ini": ini}, open(est, "w"))
        if n and n % 2000 < 50: print("pares", n, "bloque", b, "de", ult, flush=True)
    out.close(); print("pares nuevos", n, "bloque", b, "fin", ult)
    if b > ult: open(f"{D}/lista_fin", "w").write(str(b))
elif FASE == "muestra":
    P = [json.loads(l) for l in gzip.open(f"{D}/pares.jsonl.gz", "rt")]
    E = json.load(open(f"{D}/lista_estado.json")); b0, b1 = E["ini"], E["ult"]; t0, t1 = bloque_ts(b0), bloque_ts(b1)
    for p in P: p["t"] = t0 + (p["bloque"] - b0) * (t1 - t0) / (b1 - b0)   # tiempo aproximado (lineal); la vela da el exacto
    pordia = collections.defaultdict(list)
    for p in P: pordia[time.strftime("%Y-%m-%d", time.gmtime(p["t"]))].append(p)
    rng = random.Random(11); M = {}
    for d in sorted(pordia):
        L = sorted(pordia[d], key=lambda z: z["par"]); rng.shuffle(L)
        for p in L[:POR_DIA]: M[p["tok"]] = {"par": p["par"], "t": int(p["t"])}
    json.dump(M, open(f"{D}/muestra.json", "w")); print("pares", len(P), "días", len(pordia), "muestra", len(M), "por día (mediana)", sorted(len(v) for v in pordia.values())[len(pordia)//2])
elif FASE == "indices":
    # 21-dic 16:30: los RPC públicos no dan eth_getLogs histórico en BSC (403/limit exceeded/solo 50-250 bloques; sonda bsc_sonda.yml).
    # Ruta alterna: la fábrica guarda los pares en orden de creación (allPairs). Sorteo al azar de índices de los últimos DIAS días;
    # fecha exacta del par = pool_created_at de GeckoTerminal. Pares sin GT = nunca operados (se cuentan aparte).
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); K = int(os.environ.get("K", 9000))
    G = "https://api.geckoterminal.com/api/v2/networks/bsc"
    def get(u):
        for i in range(6):
            try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
            except urllib.error.HTTPError as e:
                if e.code in (404, 401): return None
                time.sleep(8 * (i + 1))
            except Exception: time.sleep(4)
    def par(i):
        r = rpc("eth_call", [{"to": FAB, "data": "0x1e3dd18b" + hex(i)[2:].rjust(64, "0")}, "latest"]); return ("0x" + r[-40:]) if r else None
    def tok01(p):
        a = rpc("eth_call", [{"to": p, "data": "0x0dfe1681"}, "latest"]); b = rpc("eth_call", [{"to": p, "data": "0xd21220a7"}, "latest"])
        return ("0x" + a[-40:]).lower() if a else None, ("0x" + b[-40:]).lower() if b else None
    def creado(p):
        r = get(f"{G}/pools/{p}"); time.sleep(2.1)
        try:
            c = r["data"]["attributes"]["pool_created_at"]; return int(time.mktime(time.strptime(c[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone)
        except Exception: return None
    n = int(rpc("eth_call", [{"to": FAB, "data": "0x574f2ba3"}, "latest"]), 16); corte = time.time() - DIAS * 86400
    est = f"{D}/indices_ini.json"
    if os.path.exists(est): E = json.load(open(est))
    else:
        lo, hi = max(0, n - 6000000), n - 1
        while hi - lo > 200:
            mid = (lo + hi) // 2; t = None
            for j in range(mid, mid + 8):
                t = creado(par(j))
                if t: break
            if t is None: lo = mid; continue
            lo, hi = (mid, hi) if t < corte else (lo, mid)
        E = {"n": n, "i0": lo, "corte": int(corte)}; json.dump(E, open(est, "w"))
    print("pares totales", E["n"], "inicio 180 d en índice", E["i0"], flush=True)
    rng = random.Random(11); idx = sorted(rng.sample(range(E["i0"], E["n"]), min(K, E["n"] - E["i0"])))[SH::NS]
    OUT = f"{D}/indices_{SH:02d}.jsonl.gz"; hecho = set()
    if os.path.exists(OUT):
        try:
            for l in gzip.open(OUT, "rt"): hecho.add(json.loads(l)["i"])
        except (EOFError, OSError, ValueError): pass
    f = gzip.open(OUT, "at"); k = 0
    for i in idx:
        if time.time() > FIN: break
        if i in hecho: continue
        p = par(i)
        if not p: continue
        a, b = tok01(p)
        if WBNB not in (a, b): f.write(json.dumps({"i": i, "par": p, "wbnb": 0}) + "\n"); f.flush(); continue
        t = creado(p); f.write(json.dumps({"i": i, "par": p, "wbnb": 1, "tok": b if a == WBNB else a, "t": t}) + "\n"); f.flush(); k += 1
    f.close(); print("shard", SH, "pares WBNB nuevos", k, "de", len(idx))
elif FASE == "junta":
    M = {}; c = collections.Counter()
    for fx in sorted(glob.glob(f"{D}/indices_*.jsonl.gz")):
        for l in gzip.open(fx, "rt"):
            o = json.loads(l); c["sorteados"] += 1
            if not o["wbnb"]: c["no WBNB"] += 1; continue
            if not o.get("t"): c["sin GT (nunca operado)"] += 1; continue
            M[o["tok"]] = {"par": o["par"], "t": o["t"]}
    json.dump(M, open(f"{D}/muestra.json", "w")); json.dump(c, open(f"{D}/muestra_conteo.json", "w")); print(dict(c), "muestra", len(M))
elif FASE == "velas":
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); OUT = f"{D}/velas_{SH:02d}.jsonl.gz"
    M = json.load(open(f"{D}/muestra.json")); hecho = set()
    for fx in glob.glob(f"{D}/velas_*.jsonl.gz"):
        try:
            for l in gzip.open(fx, "rt"): hecho.add(json.loads(l)["tok"])
        except (EOFError, OSError, ValueError): pass
    def get(u):
        for i in range(6):
            try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
            except urllib.error.HTTPError as e:
                if e.code in (404, 401): return None
                time.sleep(8 * (i + 1))
            except Exception: time.sleep(4)
    G = "https://api.geckoterminal.com/api/v2/networks/bsc"
    toks = sorted(M)[SH::NS]; f = gzip.open(OUT, "at"); n = 0
    for t in toks:
        if time.time() > FIN: break
        if t in hecho: continue
        par = M[t]["par"]; ts = M[t]["t"]
        h1 = min(ts + 1000 * 60, int(time.time()))
        r = get(f"{G}/pools/{par}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={h1}"); time.sleep(2.2)
        v = sorted(((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))
        h5 = min(h1 + 300 * 300, int(time.time())); v5 = []
        if h5 > h1 and v:
            r = get(f"{G}/pools/{par}/ohlcv/minute?aggregate=5&limit=300&currency=usd&token={t}&before_timestamp={h5}"); time.sleep(2.2)
            v5 = sorted(x for x in ((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if x[0] > h1)
        f.write(json.dumps({"tok": t, "par": par, "t": ts, "v": v, "v5": v5}) + "\n"); f.flush(); n += 1
    f.close(); print("shard", SH, "nuevos", n, "de", len(toks))
