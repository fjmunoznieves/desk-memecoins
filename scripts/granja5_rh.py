"""Granja RH parte 5 (27-dic, Fran: "si esto es estafa, ¿qué nos queda?"). ¿La sombra W-R RH limpia depende de la misma granja?
1) núcleo de la granja = billeteras en >=10 de las últimas 100 señales de granja (Transfer del token desde/hacia el PoolManager, señal ±30 min).
2) para cada token de la sombra W-R RH (limpio + venta ok + liq<=50k): Transfer desde/hacia el PoolManager entre la entrada y la salida;
   % de esos movimientos hechos por el núcleo. Salida: datos/estudios/fran23/granja5_rh*."""
import csv, json, time, urllib.request, collections, calendar, concurrent.futures as cf
U = "https://rpc.mainnet.chain.robinhood.com"; PM = "0x8366a39cc670b4001a1121b8f6a443a643e40951"
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
QUOTES = {"0x0000000000000000000000000000000000000000", "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31"}


def rpc(m, p):
    for i in range(4):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            return json.load(urllib.request.urlopen(q, timeout=30)).get("result")
        except Exception: time.sleep(min(30, 2 + 3 * i))


lat = int(rpc("eth_blockNumber", []), 16)
BT = {}
def bts(b):
    if b not in BT: BT[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return BT[b]
def bloque(ts):
    lo, hi = 1, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi


def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v





TR = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
def pad(a): return "0x" + "0" * 24 + a.lower()[2:]
def mov(tok, b0, b1):
    out = []; a = b0
    while a <= b1:
        z = min(a + 200000, b1)
        for x in rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a), "toBlock": hex(z), "topics": [TR, None, pad(PM)]}]) or []:
            out.append(("v", "0x" + x["topics"][1][-40:]))
        for x in rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a), "toBlock": hex(z), "topics": [TR, pad(PM)]}]) or []:
            out.append(("c", "0x" + x["topics"][2][-40:]))
        a = z + 1
    return out
# v3: núcleo ya medido; W-R usa pools v2/v3 -> TODOS los Transfer del token, tramos adaptativos (un None = rango con demasiados logs)
nucleo = set(json.load(open("datos/estudios/fran23/granja5_rh.json"))["nucleo"])
ERR = [0]
def logs(tok, a, z):
    L = rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a), "toBlock": hex(z), "topics": [TR]}])
    if L is not None: return L
    if z - a < 200: ERR[0] += 1; return []
    m = (a + z) // 2
    return logs(tok, a, m) + logs(tok, m + 1, z)
def mov(tok, b0, b1):
    out = []; a = b0
    while a <= b1:
        z = min(a + 20000, b1)
        for x in logs(tok, a, z):
            out.append(("v", "0x" + x["topics"][1][-40:])); out.append(("c", "0x" + x["topics"][2][-40:]))
        a = z + 1
    return out
W = [r for r in csv.DictReader(open("datos/wr_rh_sombra.tsv"), delimiter="\t")
     if r["clase"].startswith("limpio") and r["venta"] == "ok" and r["liq"] and float(r["liq"]) <= 50000 and r["usd20"]]
res = []
for r in W:
    te = int(float(r["t_entrada"])); tsal = int(float(r["t_salida"] or te + 86400))
    M = mov(r["token"], bloque(te), bloque(max(tsal, te + 60)))
    n = len(M); g = sum(1 for _, w in M if w in nucleo)
    res.append(dict(token=r["token"], sym=r["sym"], usd20=float(r["usd20"]), motivo=r["motivo"], movs=n, movs_nucleo=g, pct=round(g / n, 3) if n else None))
    print(r["sym"], n, g, flush=True)
def f(X): return f"n {len(X)} neto {sum(x['usd20'] for x in X):+.1f}"
con = [x for x in res if x["pct"] is not None]
L = [f"Granja RH parte 5 (v3, todos los Transfer, tramos adaptativos): núcleo granja {len(nucleo)} billeteras (>=10 de 100 señales). Sombra W-R RH limpia: {f(res)}",
     f"tokens W-R con algún movimiento del núcleo: {sum(1 for x in con if x['movs_nucleo'])}/{len(res)}",
     f"W-R sin núcleo (0 %): {f([x for x in con if x['movs_nucleo'] == 0])}",
     f"W-R núcleo < 20 %: {f([x for x in con if x['pct'] < 0.2])}",
     f"W-R núcleo >= 20 %: {f([x for x in con if x['pct'] >= 0.2])}",
     f"W-R sin movimientos medidos: {f([x for x in res if x['pct'] is None])} | tramos fallidos {ERR[0]}"]
json.dump(dict(resumen=L, tokens=res, nucleo=sorted(nucleo)), open("datos/estudios/fran23/granja5_rh.json", "w"), indent=1)
open("datos/estudios/fran23/granja5_rh_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
