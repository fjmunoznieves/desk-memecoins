"""25-dic: primeros ~18 min de TODOS los pares PancakeSwap V2 contra WBNB creados en 30 días (lista bsc_todo30,
sin muestra ni DexScreener). Eventos Sync/Swap/Burn por par vía Infura (BSC_RPC_URL, cuenta gratis de Fran).
Agrupa por tramos de 1.000 bloques de creación y pide getLogs con la lista de pares del tramo. Solo lectura."""
import json, gzip, os, time, urllib.request, collections
TR = os.environ.get("TRAMO", "d000_030"); D = f"datos/estudios/bsc_todo30/{TR}"
FIN = time.time() + int(os.environ.get("SEGUNDOS", 2400))
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
K = {SYNC: "S", SWAP: "W", BURN: "B"}
VENT = 2400   # bloques tras la creación (~18 min a 0,45 s)
def rpc(m, p):
    for i in range(10):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
            e = str(r.get("error")); print("err", e[:160], flush=True)
            if "more than" in e or "too many" in e.lower() or "limit" in e.lower(): return "PARTIR"
        except Exception as e:
            print("fallo", str(e)[:200], flush=True)
            if "413" in str(e): return "PARTIR"
        time.sleep(min(60, 3 * (i + 1) ** 2))
P = [json.loads(l) for l in gzip.open(f"{D}/pares.jsonl.gz", "rt")]
por = collections.defaultdict(list)
for p in P: por[p["bloque"] // 1000].append(p)
claves = sorted(por); est = f"{D}/min_estado.json"
hecho = json.load(open(est))["hecho"] if os.path.exists(est) else -1
print("pares", len(P), "tramos", len(claves), "desde", hecho, flush=True)
out = None; grupo = None; n = 0   # 25-dic: archivos por grupo de 500 tramos (límite 100 MB de GitHub)
def pedir(ps, a, b):
    r = rpc("eth_getLogs", [{"address": [p["par"] for p in ps], "fromBlock": hex(a), "toBlock": hex(b), "topics": [[SYNC, SWAP, BURN]]}])
    if r == "PARTIR" and len(ps) > 1:
        h = len(ps) // 2; x, y = pedir(ps[:h], a, b), pedir(ps[h:], a, b)
        return None if x is None or y is None else x + y
    if r == "PARTIR" and b - a > 20:   # un solo par con >10.000 eventos: partir el rango de bloques
        m = (a + b) // 2; x, y = pedir(ps, a, m), pedir(ps, m + 1, b)
        return None if x is None or y is None else x + y
    if r == "PARTIR": return []
    return r
for c in claves:
    if c <= hecho: continue
    if time.time() > FIN: break
    ps = por[c]; a = c * 1000; b = a + 999 + VENT
    L = pedir(ps, a, b); time.sleep(0.6)
    if L is None:
        malos = globals().get("malos", 0) + 1; globals()["malos"] = malos
        print("tramo sin datos", c, "reintento", malos, flush=True)
        if malos > 5: break
        time.sleep(90); L = pedir(ps, a, b)
        if L is None: continue_ok = False; break
    ev = collections.defaultdict(list); b0 = {p["par"].lower(): p["bloque"] for p in ps}
    for x in L:
        pa = x["address"].lower(); bl = int(x["blockNumber"], 16)
        if pa not in b0 or bl > b0[pa] + VENT: continue
        d = x["data"][2:]; v = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
        ev[pa].append([bl - b0[pa], int(x["logIndex"], 16), K[x["topics"][0]]] + [float(z) for z in v])
    if c // 500 != grupo:
        if out: out.close()
        grupo = c // 500; out = gzip.open(f"{D}/min_g{grupo}.jsonl.gz", "at")
    for p in ps:
        out.write(json.dumps({"par": p["par"], "tok": p["tok"], "bloque": p["bloque"], "ev": ev.get(p["par"].lower(), [])}) + "\n")
    n += len(ps); hecho = c
    json.dump({"hecho": hecho}, open(est, "w"))
    if n % 2000 < len(ps): out.flush(); print("pares", n, "tramo", c, flush=True)
if out: out.close()
print("pares hechos", n, "último tramo", hecho, "de", claves[-1])
if hecho >= claves[-1]: open(f"{D}/min_fin", "w").write("1")
