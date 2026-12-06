"""Universo de 180 días SIN SESGO (Fran OK 6-dic 10:04 UTC, tarjeta "Sí, muestra de 9.000 en 180 días"): migraciones pump.fun de los
últimos ~175 días (GeckoTerminal gratis no da velas de 1 min de más de ~178 días), sorteo al azar de 50 por día (semilla 11), sin mirar
el resultado. Fases (FASE): lista = firmas de la cuenta que firma las migraciones (RPC público, se descubre desde firmas conocidas del
grabador); muestra = sorteo por día + mint de cada transacción; velas = GT 1 min 1000 min desde la migración + 5 min 1000 velas después
(mismo formato que solana_migraciones/velas.jsonl.gz), sharded. Solo lectura, sin Helius, sin claves."""
import json, gzip, os, time, random, urllib.request, urllib.error, collections
D = "datos/estudios/mig180"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
DIAS = int(os.environ.get("DIAS", 175)); POR_DIA = int(os.environ.get("POR_DIA", 50))
RPCS = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
def rpc(m, params):
    for i in range(10):
        u = RPCS[i % len(RPCS)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
            print("rpc error", u, str(r.get("error"))[:200])
        except Exception as e: print("rpc fallo", u, str(e)[:120])
        time.sleep(3 * (i + 1))
    return None
def tx(sig):
    return rpc("getTransaction", [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}])
if FASE == "lista":
    # firmas de migración conocidas (grabador, rama datos-solana-min) → cuenta que paga/firma
    conocidas = json.load(open(f"{D}/firmas_conocidas.json"))
    pag = collections.Counter()
    for s in conocidas[:5]:
        t = tx(s); time.sleep(1)
        if not t: continue
        ks = t["transaction"]["message"]["accountKeys"]
        firm = [k["pubkey"] for k in ks if k.get("signer")]
        print("firma", s[:12], "firmantes", firm); pag.update(firm)
    cuenta = pag.most_common(1)[0][0]; print("cuenta de migración:", cuenta, dict(pag))
    corte = time.time() - DIAS * 86400; antes = None; n = 0
    out = gzip.open(f"{D}/firmas.jsonl.gz", "wt")
    while time.time() < FIN:
        p = {"limit": 1000}
        if antes: p["before"] = antes
        r = rpc("getSignaturesForAddress", [cuenta, p]); time.sleep(1.5)
        if not r: print("sin respuesta, corto"); break
        for x in r:
            if x.get("err") is None and x.get("blockTime"): out.write(json.dumps({"sig": x["signature"], "t": x["blockTime"]}) + "\n"); n += 1
        antes = r[-1]["signature"]; ult = r[-1].get("blockTime") or 0
        print("firmas", n, "hasta", time.strftime("%Y-%m-%d %H:%M", time.gmtime(ult)), flush=True)
        if ult < corte or len(r) < 1000: break
    out.close(); json.dump({"cuenta": cuenta, "n": n}, open(f"{D}/cuenta.json", "w"))
elif FASE == "muestra":
    F = [json.loads(l) for l in gzip.open(f"{D}/firmas.jsonl.gz", "rt")]
    pordia = collections.defaultdict(list)
    for x in F: pordia[time.strftime("%Y-%m-%d", time.gmtime(x["t"]))].append(x)
    rng = random.Random(11); sel = []
    for d in sorted(pordia): L = sorted(pordia[d], key=lambda z: z["sig"]); rng.shuffle(L); sel += L[:POR_DIA * 2]  # 2x por si hay firmas que no son migración
    M = json.load(open(f"{D}/muestra.json")) if os.path.exists(f"{D}/muestra.json") else {}
    hechas = set(json.load(open(f"{D}/muestra_hechas.json"))) if os.path.exists(f"{D}/muestra_hechas.json") else set()
    cuenta_dia = collections.Counter(time.strftime("%Y-%m-%d", time.gmtime(t)) for t in M.values())
    for x in sel:
        if time.time() > FIN: break
        d = time.strftime("%Y-%m-%d", time.gmtime(x["t"]))
        if x["sig"] in hechas or cuenta_dia[d] >= POR_DIA: continue
        t = tx(x["sig"]); time.sleep(0.6); hechas.add(x["sig"])
        if not t: continue
        logs = " ".join(t.get("meta", {}).get("logMessages") or [])
        mints = {b["mint"] for b in (t.get("meta", {}).get("postTokenBalances") or []) if b["mint"].endswith("pump")}
        if "Migrate" in logs or "migrate" in logs:
            for m in mints: M.setdefault(m, x["t"]); cuenta_dia[d] += 1
        if len(hechas) % 200 == 0:
            json.dump(M, open(f"{D}/muestra.json", "w")); json.dump(sorted(hechas), open(f"{D}/muestra_hechas.json", "w")); print("muestra", len(M), "revisadas", len(hechas), flush=True)
    json.dump(M, open(f"{D}/muestra.json", "w")); json.dump(sorted(hechas), open(f"{D}/muestra_hechas.json", "w")); print("muestra", len(M), "días", len(cuenta_dia))
    if time.time() < FIN: open(f"{D}/muestra_fin", "w").write(str(len(M)))  # terminó la lista sin agotar el tiempo
elif FASE == "velas":
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); OUT = f"{D}/velas_{SH:02d}.jsonl.gz"
    M = json.load(open(f"{D}/muestra.json")); hecho = set()
    import glob  # 6-dic: la muestra crece y cambia el reparto por shard -> mirar TODOS los velas_*.jsonl.gz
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
    G = "https://api.geckoterminal.com/api/v2/networks/solana"
    toks = sorted(M)[SH::NS]; f = gzip.open(OUT, "at"); n = 0
    for t in toks:
        if time.time() > FIN: break
        if t in hecho: continue
        ts = int(M[t]); d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(2.2)
        P = [(p["attributes"]["address"], ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")) for p in (d or {}).get("data") or []]
        amm = [p for p in P if p[1] and p[1] != "pump-fun"]; v = []; v5 = []
        if amm:
            h1 = min(ts + 1000 * 60, int(time.time()))
            r = get(f"{G}/pools/{amm[0][0]}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={h1}"); time.sleep(2.2)
            v = sorted(((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))
            h5 = min(h1 + 1000 * 300, int(time.time()))
            if h5 > h1:
                r = get(f"{G}/pools/{amm[0][0]}/ohlcv/minute?aggregate=5&limit=1000&currency=usd&token={t}&before_timestamp={h5}"); time.sleep(2.2)
                v5 = sorted(x for x in ((r or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if x[0] > h1)
        f.write(json.dumps({"tok": t, "mig_ts": ts, "pool": amm[0][0] if amm else None, "dex": amm[0][1] if amm else None, "v": v, "v5": v5}) + "\n"); f.flush(); n += 1
    f.close(); print("shard", SH, "nuevos", n, "de", len(toks))
