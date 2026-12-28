"""28-dic (Fran: combinar análisis): ANILLO DE RUG sobre BSC minuto 1. Regla fijada ANTES de medir (igual que anillo_evm):
tempranos = destinatarios ('to') de compras (WBNB entra al par) en los primeros 30 s desde el 1.er swap del par.
Historial = señales previas de datos/bsc_min1_papel.tsv ya cerradas (t_salida < t), muerto = motivo 'rug'.
MARCA: algún temprano estuvo en >=2 señales previas cerradas y >=30 % murieron.
Mide sobre la sombra con COBRO REAL corregido (cobro_sombra.json, mediana por billetera, excluye fracción>1,05): neto marcadas vs no marcadas,
sin top3, días, y control al azar (quitar al azar el mismo número). Salida datos/estudios/bsc_todo30/anillo_bscmin1_resumen.txt"""
import json, os, time, urllib.request, collections, statistics as st, csv, calendar, random
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"; WB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
        except Exception as e: print("fallo", str(e)[:120], flush=True)
        time.sleep(min(60, 3 * (i + 1) ** 2))
    return None
ts = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
lat = int(rpc("eth_blockNumber", []), 16); BT = {}
def bts(b):
    if b not in BT: BT[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return BT[b]
def bloque(t):
    lo, hi = lat - 2_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < t: lo = mid
        else: hi = mid
    return hi
F = sorted([f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("par")], key=lambda f: f["t_senal_utc"])
print("señales", len(F), flush=True)
# bloques por interpolación (1 búsqueda binaria por hora)
ANC = {}
def blq(t):
    h = t - t % 3600
    if h not in ANC: ANC[h] = bloque(h)
    if h + 3600 not in ANC: ANC[h + 3600] = bloque(h + 3600)
    return int(ANC[h] + (t - h) * (ANC[h + 3600] - ANC[h]) / 3600)
TEMP = {}
for i, f in enumerate(F):
    if i % 50 == 0: print("progreso", i, flush=True)
    t = ts(f["t_senal_utc"]); par = f["par"].lower(); tok = f["contrato"].lower()
    try: a, z = blq(t - 150), blq(t + 5)
    except Exception: continue
    L = rpc("eth_getLogs", [{"address": par, "fromBlock": hex(a), "toBlock": hex(z), "topics": [SWAP]}]) or []
    if not L: continue
    t0 = int(L[0]["blockNumber"], 16); w30 = t0 + 70   # ~0,45 s por bloque → 30 s
    wb0 = WB < tok   # token0 = dirección menor
    W = set()
    for g in L:
        if int(g["blockNumber"], 16) > w30: break
        d = g["data"][2:]; a0i, a1i = int(d[0:64], 16), int(d[64:128], 16)
        if (a0i if wb0 else a1i) > 0: W.add("0x" + g["topics"][2][-40:])
    TEMP[par] = W
H = collections.defaultdict(list); MARCA = {}
for f in F:
    t = ts(f["t_senal_utc"]); par = f["par"].lower(); m = False
    for w in TEMP.get(par, ()):
        h = [d for tc, d in H[w] if tc < t]
        if len(h) >= 2 and sum(h) >= 0.3 * len(h): m = True; break
    MARCA[par] = m
    fin = ts(f["t_salida_utc"]) if f.get("t_salida_utc") else t + 86400
    for w in TEMP.get(par, ()): H[w].append((fin, f.get("motivo") == "rug"))
J = json.load(open("datos/estudios/bsc_todo30/cobro_sombra.json")); X = []
for j in J:
    r = [b[1] / (b[0] * b[2]) for b in j["bil"] if b[0] > 0 and 0.05 < b[2] <= 1.05]
    if r and j["par"].lower() in TEMP: X.append(dict(u=20 * st.median(r) - 20, m=MARCA.get(j["par"].lower(), False), dia=j["dia"]))
L2 = []
def p(s): L2.append(s); print(s, flush=True)
p(f"Anillo de rug sobre BSC minuto 1 (sombra con cobro real corregido) | regla fijada antes | señales con tempranos {len(TEMP)}/{len(F)}")
for lab, mm in (("MARCADAS", True), ("NO marcadas", False)):
    u = [x["u"] for x in X if x["m"] == mm]; D = collections.defaultdict(float)
    for x in X:
        if x["m"] == mm: D[x["dia"]] += x["u"]
    p(f"{lab}: n {len(u)} | ganancias {sum(v for v in u if v>0):+.0f} / pérdidas {sum(v for v in u if v<=0):+.0f} | neto {sum(u):+.0f} | sin top3 {sum(sorted(u)[:-3]):+.0f} | días + {sum(v>0 for v in D.values())}/{len(D)}")
nm = [x["u"] for x in X if not x["m"]]; todos = [x["u"] for x in X]; random.seed(7)
if nm and len(nm) < len(todos):
    S = [sum(random.sample(todos, len(nm))) for _ in range(1000)]
    p(f"AZAR (quitar al azar las mismas): mediana {sorted(S)[500]:+.0f} | sorteos >= no marcadas {sum(s >= sum(nm) for s in S)/10:.1f} %")
open("datos/estudios/bsc_todo30/anillo_bscmin1_resumen.txt", "w").write("\n".join(L2) + "\n")
json.dump({k: sorted(v) for k, v in TEMP.items()}, open("datos/estudios/bsc_todo30/anillo_bscmin1_tempranos.json", "w"))
