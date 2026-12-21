"""Universo ROBINHOOD de 180 días (cadena desde 30-abr-2026) SIN SESGO (21-dic, Fran: "patrón con el histórico de 180 días, que no sean estafa"; el de Solana es mig180).
Fases (FASE):
  lista  = eventos PairCreated de la fábrica PancakeSwap V2 contra WBNB en los últimos DIAS días (RPC públicos, eth_getLogs por tramos).
  muestra= sorteo al azar de POR_DIA pares por día (semilla 11), sin mirar el resultado.
  velas  = GeckoTerminal: velas 1 min (1000) desde la creación del par + 5 min (300) después, del MISMO par. Por shards.
Solo lectura, sin claves. Salida datos/estudios/bsc180/."""
import json, gzip, os, time, random, urllib.request, urllib.error, collections, glob
D = "datos/estudios/rh180"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
DIAS = int(os.environ.get("DIAS", 178)); POR_DIA = int(os.environ.get("POR_DIA", 50))
FAB = "0xcA143Ce32Fe78f1f7019d7d551a6402fC5350c73"; TOPIC = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
RPCS = ["https://rpc.mainnet.chain.robinhood.com"]
malos = collections.Counter()
def rpc(m, params, tries=8):
    for i in range(tries):
        L = sorted(RPCS, key=lambda u: malos[u]); u = L[i % len(L)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-scan"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
            malos[u] += 1; print("rpc error", u, str(r.get("error"))[:160], flush=True)
        except Exception as e: malos[u] += 1; print("rpc fallo", u, str(e)[:100], flush=True)
        time.sleep(1 + i)
    return None
def bloque_ts(b): r = rpc("eth_getBlockByNumber", [hex(b), False]); return int(r["timestamp"], 16) if r else None
if FASE == "lista":
    FAB2 = "0x8bceaa40b9acdfaedf85adf4ff01f5ad6517937f"; SWAP4 = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
    INIT4 = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
    ult = int(rpc("eth_blockNumber", []), 16); tult = bloque_ts(ult); corte = tult - DIAS * 86400
    lo, hi = 1, ult
    while hi - lo > 1000:
        mid = (lo + hi) // 2; t = bloque_ts(mid)
        if t is None: break
        lo, hi = (mid, hi) if t < corte else (lo, mid)
    ini = lo; print("bloques", ini, "->", ult, flush=True)
    # PoolManager v4 = emisor de los Swap de un pool v4 conocido (sonda 21-dic)
    pm = None
    for k in range(40):
        r = rpc("eth_getLogs", [{"fromBlock": hex(ult - 25000 * (k + 1)), "toBlock": hex(ult - 25000 * k), "topics": [SWAP4]}], tries=4) or []
        if r: pm = collections.Counter(x["address"] for x in r).most_common(1)[0][0]; break
    print("PoolManager v4", pm, flush=True)
    est = f"{D}/lista_estado.json"; st_ = json.load(open(est)) if os.path.exists(est) else {"b": ini}
    out = gzip.open(f"{D}/pares.jsonl.gz", "at"); b = st_["b"]; paso = 1000000; n = 0
    while b <= ult and time.time() < FIN:
        hasta = min(ult, b + paso - 1); ok = True
        for addr, topic, tipo in ((FAB2, TOPIC, "v2"), (pm, INIT4, "v4")):
            if not addr: continue
            r = rpc("eth_getLogs", [{"address": addr, "topics": [topic], "fromBlock": hex(b), "toBlock": hex(hasta)}], tries=4)
            if r is None: ok = False; break
            for x in r:
                if tipo == "v2": c0 = "0x" + x["topics"][1][-40:]; c1 = "0x" + x["topics"][2][-40:]; par = "0x" + x["data"][26:66]
                else: par = x["topics"][1]; c0 = "0x" + x["topics"][2][-40:]; c1 = "0x" + x["topics"][3][-40:]
                out.write(json.dumps({"c0": c0, "c1": c1, "par": par, "tipo": tipo, "bloque": int(x["blockNumber"], 16)}) + "\n"); n += 1
        if not ok: paso = max(50000, paso // 2); continue
        b = hasta + 1; json.dump({"b": b, "ult": ult, "ini": ini, "pm": pm}, open(est, "w"))
        print("pares", n, "bloque", b, "de", ult, flush=True)
    out.close(); print("pares nuevos", n)
    if b > ult: open(f"{D}/lista_fin", "w").write(str(b))
elif FASE == "muestra":
    P = [json.loads(l) for l in gzip.open(f"{D}/pares.jsonl.gz", "rt")]
    base = {a for a, _ in collections.Counter([p["c0"] for p in P] + [p["c1"] for p in P]).most_common(5)}; print("bases", base)
    for p in P: p["tok"] = p["c1"] if p["c0"] in base else p["c0"]
    P = [p for p in P if (p["c0"] in base) != (p["c1"] in base)]
    E = json.load(open(f"{D}/lista_estado.json")); b0, b1 = E["ini"], E["ult"]; t0, t1 = bloque_ts(b0), bloque_ts(b1)
    for p in P: p["t"] = t0 + (p["bloque"] - b0) * (t1 - t0) / (b1 - b0)   # tiempo aproximado (lineal); la vela da el exacto
    pordia = collections.defaultdict(list)
    for p in P: pordia[time.strftime("%Y-%m-%d", time.gmtime(p["t"]))].append(p)
    rng = random.Random(11); M = {}
    for d in sorted(pordia):
        L = sorted(pordia[d], key=lambda z: z["par"]); rng.shuffle(L)
        for p in L[:POR_DIA]: M[p["tok"]] = {"par": p["par"], "t": int(p["t"])}
    json.dump(M, open(f"{D}/muestra.json", "w")); print("pares", len(P), "días", len(pordia), "muestra", len(M), "por día (mediana)", sorted(len(v) for v in pordia.values())[len(pordia)//2])
elif FASE == "fechas":
    # 21-dic 16:20: la fecha de muestra era lineal por bloque (aprox.); aquí se pone la hora EXACTA del bloque de creación.
    M = json.load(open(f"{D}/muestra.json")); pb = {}
    want = {v["par"] for v in M.values()}
    for l in gzip.open(f"{D}/pares.jsonl.gz", "rt"):
        o = json.loads(l)
        if o["par"] in want: pb[o["par"]] = o["bloque"]
    n = 0
    for t, v in M.items():
        if time.time() > FIN: break
        if v.get("exacta"): continue
        b = pb.get(v["par"]); ts = bloque_ts(b) if b else None
        if ts: v["t"] = ts; v["bloque"] = b; v["exacta"] = 1; n += 1
        if n % 500 == 0: json.dump(M, open(f"{D}/muestra.json", "w"))
    json.dump(M, open(f"{D}/muestra.json", "w")); print("fechas exactas nuevas", n, "total", sum(1 for v in M.values() if v.get("exacta")), "de", len(M))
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
    G = "https://api.geckoterminal.com/api/v2/networks/robinhood"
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
