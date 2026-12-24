"""Solana COMPLETO por tramos de 30 días (24-dic, Fran: "datos reales, nada de estimación"; idea Fran de a 30 días).
TODAS las migraciones pump.fun del tramo (no muestra). Fases:
  lista  = todas las firmas de la cuenta de migración en [T0, T1) (RPC público).
  precio = por firma (shard i % NS): mint (getTransaction) → pool en GeckoTerminal → velas de 1 h, 7 días desde la migración.
MC = precio USD × 1.000 millones (supply fijo de pump.fun, medido, no supuesto). Solo lectura, sin claves."""
import json, gzip, os, time, urllib.request, sys
sys.path.insert(0, os.path.dirname(__file__)); from gt_comun import gt, velas_hora
T1 = int(os.environ.get("T1", 1798106400)); T0 = int(os.environ.get("T0", 1795514400)); TR = os.environ.get("TRAMO", "d000_030")
D = f"datos/estudios/sol_todo30/{TR}"; os.makedirs(D, exist_ok=True)
FASE = os.environ.get("FASE", "lista"); FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
CUENTA = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"
RPCS = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
def rpc(m, params):
    for i in range(8):
        u = RPCS[i % len(RPCS)]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": params}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(2 * (i + 1))
    return None
if FASE == "lista":
    out = []; antes = None
    while True:
        p = {"limit": 1000}
        if antes: p["before"] = antes
        r = rpc("getSignaturesForAddress", [CUENTA, p]); time.sleep(1.2)
        if not r: print("sin respuesta"); break
        for x in r:
            t = x.get("blockTime") or 0
            if x.get("err") is None and T0 <= t < T1: out.append({"sig": x["signature"], "t": t})
        antes = r[-1]["signature"]; ult = r[-1].get("blockTime") or 0
        print("firmas", len(out), "hasta", time.strftime("%Y-%m-%d %H:%M", time.gmtime(ult)), flush=True)
        if ult < T0 or len(r) < 1000: break
    json.dump(out, gzip.open(f"{D}/firmas.json.gz", "wt")); print("FIRMAS", len(out))
else:
    SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 3))
    F = json.load(gzip.open(f"{D}/firmas.json.gz", "rt"))[SH::NS]
    OUT = f"{D}/precio_{SH:02d}.jsonl.gz"; hechas = set()
    if os.path.exists(OUT):
        try:
            for l in gzip.open(OUT, "rt"): hechas.add(json.loads(l)["sig"])
        except (EOFError, OSError): pass
    f = gzip.open(OUT, "at"); n = 0
    for x in F:
        if time.time() > FIN: break
        if x["sig"] in hechas: continue
        t = rpc("getTransaction", [x["sig"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]); time.sleep(0.4)
        o = {"sig": x["sig"], "t": x["t"], "mint": None, "pool": None, "v": None}
        if t:
            logs = " ".join(t.get("meta", {}).get("logMessages") or [])
            ms = sorted({b["mint"] for b in (t.get("meta", {}).get("postTokenBalances") or []) if b["mint"].endswith("pump")})
            o["migra"] = "igrate" in logs
            if ms and o["migra"]:
                o["mint"] = ms[0]
                # 24-dic 12:20: el pool sale de la misma transacción (dueño de la cuenta con más tokens del mint), sin gastar una consulta a GT
                bal = [b for b in (t.get("meta", {}).get("postTokenBalances") or []) if b["mint"] == ms[0] and b.get("owner")]
                bal = sorted(bal, key=lambda b: -float((b.get("uiTokenAmount") or {}).get("uiAmount") or 0))
                if bal: o["pool"] = bal[0]["owner"]; o["dex"] = "pumpswap(tx)"; o["v"] = velas_hora("solana", o["pool"], x["t"])
                if not o["v"]:
                    r = gt(f"/networks/solana/tokens/{ms[0]}/pools?page=1")
                    P = (r or {}).get("data") or []
                    P = sorted(P, key=lambda p: (p["relationships"]["dex"]["data"]["id"] != "pumpswap", -float(p["attributes"].get("reserve_in_usd") or 0)))
                    if P:
                        o["pool"] = P[0]["attributes"]["address"]; o["dex"] = P[0]["relationships"]["dex"]["data"]["id"]
                        o["v"] = velas_hora("solana", o["pool"], x["t"])
        f.write(json.dumps(o) + "\n"); n += 1
        if n % 50 == 0: f.flush(); print("hechas", n, flush=True)
    f.close(); print(f"shard {SH}: hechas {n} en esta corrida, total {len(hechas) + n} de {len(F)}")
    if len(hechas) + n >= len(F): open(f"{D}/precio_{SH:02d}.fin", "w").write("1")
