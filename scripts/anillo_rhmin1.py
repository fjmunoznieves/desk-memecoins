"""Anillo de rug aplicado a RH minuto 1 en papel (datos/rh_min1_papel.tsv), regla fijada ANTES de medir (28-dic 02:50 UTC), misma que anillo_evm:
tempranos = billeteras (tx.from) que hacen swap en el pool en los primeros 30 s desde su primer swap; MUERTO = motivo 'rug' en la tabla.
MARCA: algún temprano fue temprano en >=2 señales anteriores ya cerradas (t_salida < t actual) y >=30 % de esas murieron.
Mide: neto de marcadas vs no marcadas (usd20 de la tabla, 6 %), por periodo 23-25 / 26-28 dic, y control al azar del mismo tamaño.
Lectura en cadena: Swap logs del PoolManager v4 por pool; bloques por interpolación de una muestra de timestamps."""
import csv, json, os, time, urllib.request, bisect, collections, random, datetime as dt, concurrent.futures as cf
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=30))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(1 + 2 * i)
ts = lambda s: dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
R = [r for r in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if r["estado"] == "cerrada" and len(r["pool"]) == 66]
print("señales cerradas v4", len(R), flush=True)
lat = int(rpc("eth_blockNumber", []), 16); MAP = []
t_min = min(ts(r["t_senal_utc"]) for r in R) - 3600
b = lat
while True:   # muestra de timestamps cada 50k bloques hacia atrás
    blk = rpc("eth_getBlockByNumber", [hex(b), False]); t = int(blk["timestamp"], 16); MAP.append((t, b))
    if t < t_min or b < 50000: break
    b -= 50000
MAP.sort(); KT = [x[0] for x in MAP]
def bloque(t):
    i = min(max(bisect.bisect_left(KT, t), 1), len(MAP) - 1); (t0, b0), (t1, b1) = MAP[i - 1], MAP[i]
    return int(b0 + (t - t0) * (b1 - b0) / max(t1 - t0, 1e-9))
def tempranos(r):
    te = ts(r["t_senal_utc"]); a = bloque(te - 150); z = bloque(te + 5)
    L = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(a), "toBlock": hex(z), "topics": [SWAP, r["pool"]]}]) or []
    if not L: return None
    bl = sorted({int(g["blockNumber"], 16) for g in L}); txs = {g["transactionHash"] for g in L}
    B = {}
    for x in bl[:40]:
        blk = rpc("eth_getBlockByNumber", [hex(x), True])
        if blk: B[x] = blk
    if not B: return None
    t0 = min(int(v["timestamp"], 16) for v in B.values()); W = set()
    for x, blk in B.items():
        if int(blk["timestamp"], 16) > t0 + 30: continue
        for tx in blk["transactions"]:
            if tx["hash"] in txs: W.add(tx["from"].lower())
    return sorted(W)
with cf.ThreadPoolExecutor(4) as ex: E = list(ex.map(tempranos, R))
print("con tempranos", sum(1 for e in E if e), flush=True)
hist = collections.defaultdict(list); X = []
for r, e in sorted(zip(R, E), key=lambda z: ts(z[0]["t_senal_utc"])):
    t = ts(r["t_senal_utc"]); m = False
    for w in e or []:
        h = [d for tc, d in hist[w] if tc < t]
        if len(h) >= 2 and sum(h) >= 0.3 * len(h): m = True; break
    X.append(dict(t=t, usd=float(r["usd20"]), marca=m, rug=r["motivo"] == "rug", tiene=bool(e)))
    for w in e or []: hist[w].append((ts(r["t_salida_utc"]) if r["t_salida_utc"] else t + 86400, r["motivo"] == "rug"))
L = []
def p(s): L.append(s); print(s)
p("Anillo de rug sobre RH minuto 1 en papel (incluye granja; 20 USD, 6 %) | regla fijada antes")
c = dt.datetime(2026, 12, 26, tzinfo=dt.timezone.utc).timestamp(); random.seed(7)
for nom, f in (("23-25 dic", lambda t: t < c), ("26-28 dic", lambda t: t >= c)):
    A = [x for x in X if f(x["t"]) and x["tiene"]]
    for lab, mm in (("MARCADAS", True), ("no marcadas", False)):
        u = [x["usd"] for x in A if x["marca"] == mm]
        p(f"{nom} {lab}: n {len(u)} | rugs {sum(1 for x in A if x['marca']==mm and x['rug'])} | ganancias {sum(v for v in u if v>0):+.0f} / pérdidas {sum(v for v in u if v<=0):+.0f} | neto {sum(u):+.0f} | sin top3 {sum(sorted(u)[:-3]):+.0f}")
    nm = [x["usd"] for x in A if not x["marca"]]; todos = [x["usd"] for x in A]
    if nm and len(todos) > len(nm):
        sims = [sum(random.sample(todos, len(nm))) for _ in range(1000)]
        p(f"   AZAR (quitar al azar las mismas): mediana {sorted(sims)[500]:+.0f} | sorteos >= no marcadas {sum(1 for s in sims if s >= sum(nm))/10:.1f} %")
os.makedirs("datos/estudios/fran23", exist_ok=True)
open("datos/estudios/fran23/anillo_rhmin1_resumen.txt", "w").write("\n".join(L) + "\n")
