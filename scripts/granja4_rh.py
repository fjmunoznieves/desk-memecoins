"""Granja RH parte 4 (27-dic). Ventas REALES de billeteras por token en 24 h, con los Transfer del token hacia el PoolManager
(vender en Uniswap v4 = el token sale de la billetera hacia el PoolManager). Para las últimas N señales de granja.
'Repetidora' = billetera que vende en >=K tokens de la muestra; se reporta con K=3 (granja amplia) y K=10/K=25 (solo la granja
más repetida; los bots de afuera que compran algunos tokens quedan como externos). Salida: datos/estudios/fran23/granja4_rh*."""
import csv, json, time, urllib.request, collections, calendar, concurrent.futures as cf
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
QUOTES = {"0x0000000000000000000000000000000000000000", "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31"}


def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            return json.load(urllib.request.urlopen(q, timeout=30)).get("result")
        except Exception: time.sleep(1 + 2 * i)


lat = int(rpc("eth_blockNumber", []), 16)
BT = {}
def bts(b):
    if b not in BT: BT[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return BT[b]
def bloque(ts):
    lo, hi = lat - 3_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi


def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v




import os
N = int(os.environ.get("N", "2000"))
TR = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
def pad(a): return "0x" + "0" * 24 + a.lower()[2:]
SEL = os.environ.get("SEL", "")
if SEL == "botfalla":   # 30-dic: las señales que el bot simuló (ok vs venta_falla) -> ¿alguien de afuera vendió?
    F = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f["estado"] == "cerrada" and f.get("bot_sim") in ("ok", "venta_falla")]
else:
    F = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f["estado"] == "cerrada" and f["t_senal_utc"][15] == "9"][-N:]
SUF = "_botfalla" if SEL == "botfalla" else ""
res = []
for f in F:
    ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    b0 = bloque(ts - 240); b1 = min(bloque(ts + 86400), lat); be = bloque(ts)
    ven = []; com = []
    paso = 200000; a = b0
    while a <= b1:
        z = min(a + paso, b1)
        ven += rpc("eth_getLogs", [{"address": f["contrato"], "fromBlock": hex(a), "toBlock": hex(z), "topics": [TR, None, pad(PM)]}]) or []
        com += rpc("eth_getLogs", [{"address": f["contrato"], "fromBlock": hex(a), "toBlock": hex(z), "topics": [TR, pad(PM)]}]) or []
        a = z + 1
    V = [("0x" + x["topics"][1][-40:], int(x["blockNumber"], 16)) for x in ven]
    C = [("0x" + x["topics"][2][-40:], int(x["blockNumber"], 16)) for x in com]
    res.append(dict(t=f["t_senal_utc"], contrato=f["contrato"], motivo=f["motivo"], be=be, V=V, C=C, bot=f.get("bot_sim", "")))
    print(f["t_senal_utc"], f["contrato"], f["motivo"], "ventas", len(V), "compras", len(C), flush=True)
cnt = collections.Counter()
for r in res:
    for w in {w for w, b in r["V"]} | {w for w, b in r["C"]}: cnt[w] += 1
L = [f"Granja RH parte 4: ventas reales en 24 h por token (Transfer hacia el PoolManager), {len(res)} señales {res[0]['t'] if res else ''} a {res[-1]['t'] if res else ''}"]
L.append("ojo: si se compra por un router, el que recibe el token puede ser el router; la venta sí sale de la billetera")
out = {}
for K in (3, 10, 25):
    rep = {w for w, n in cnt.items() if n >= K}
    sv = 0; sv_tp = 0; sv_rug = 0; tk = []
    for r in res:
        ext_v = {w for w, b in r["V"] if w not in rep}
        ext_v_desp = {w for w, b in r["V"] if w not in rep and b > r["be"]}
        ext_c = {w for w, b in r["C"] if w not in rep}
        tk.append(dict(contrato=r["contrato"], motivo=r["motivo"], ext_compradores=len(ext_c), ext_vendedores=len(ext_v), ext_vendedores_tras_senal=len(ext_v_desp)))
        if ext_v_desp:
            sv += 1; sv_tp += r["motivo"] == "tp"; sv_rug += r["motivo"] == "rug"
    out[K] = tk
    n_tp = sum(1 for r in res if r["motivo"] == "tp"); n_rug = sum(1 for r in res if r["motivo"] == "rug")
    L.append(f"K={K}: repetidoras {len(rep)} | tokens con venta real de no repetidora tras la señal: {sv}/{len(res)} (tp {sv_tp}/{n_tp}, rug {sv_rug}/{n_rug}) | con compra de no repetidora: {sum(1 for t in tk if t['ext_compradores'])}")
rep = {w for w, n in cnt.items() if n >= 10}
for dia in sorted({r["t"][:10] for r in res}):
    D = [r for r in res if r["t"][:10] == dia]
    sv = [r for r in D if any(w not in rep and b > r["be"] for w, b in r["V"])]
    sc = [r for r in D if any(w not in rep for w, b in r["C"])]
    L.append(f"día {dia} (K=10): tokens {len(D)} | con compra externa {len(sc)} | con venta externa real tras la señal {len(sv)} | tp {sum(1 for r in sv if r['motivo']=='tp')}/{sum(1 for r in D if r['motivo']=='tp')} rug {sum(1 for r in sv if r['motivo']=='rug')}/{sum(1 for r in D if r['motivo']=='rug')}")
L.append("repetición de billeteras (en cuántos tokens aparece): " + str(sorted(collections.Counter(min(n, 30) for n in cnt.values()).items())))
if SEL == "botfalla":
    for K in (3, 10):
        rep = {w for w, n in cnt.items() if n >= K}
        for g in ("ok", "venta_falla"):
            G = [r for r in res if r["bot"] == g]
            sv = [r for r in G if any(w not in rep and b > r["be"] for w, b in r["V"])]
            L.append(f"BOT {g} (K={K}): tokens {len(G)} | con venta real de billetera externa tras la señal {len(sv)} | tp {sum(1 for r in sv if r['motivo']=='tp')}/{sum(1 for r in G if r['motivo']=='tp')}")
    for r in res:
        if r["bot"] == "venta_falla":
            rep = {w for w, n in cnt.items() if n >= 10}
            L.append(f"  falla {r['t']} {r['contrato']} {r['motivo']} vendedores externos tras señal {len({w for w, b in r['V'] if w not in rep and b > r['be']})} | vendedores totales {len({w for w, b in r['V']})}")
json.dump(dict(resumen=L, por_k=out), open(f"datos/estudios/fran23/granja4_rh{SUF}.json", "w"), indent=1)
open(f"datos/estudios/fran23/granja4_rh{SUF}_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
