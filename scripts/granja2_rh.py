"""Granja reloj RH, parte 2 (24-dic, Fran: '¿qué está pasando?'). Solo lectura: getLogs/getTransaction.
Para 40 tokens reloj (señal minuto x9) y 40 otros del papel en vivo: cada swap del pool desde el nacimiento hasta
+30 min de la señal, con quién lo hizo (tx.from), si compra o vende y cuánto ETH.
Billetera 'granja' = aparece en >=3 tokens reloj distintos de la muestra. Pregunta: ¿quién compra DESPUÉS de nuestra
entrada (lo que lleva el precio a x2): la granja o gente de afuera?
Salida: datos/estudios/fran23/granja2_rh.json"""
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


F = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f["estado"] == "cerrada"]
reloj = [f for f in F if f["t_senal_utc"][15] == "9"][-40:]; otros = [f for f in F if f["t_senal_utc"][15] != "9"][-40:]
res = []
for grupo, L in (("reloj", reloj), ("otro", otros)):
    for f in L:
        ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
        b0 = bloque(ts - 240); b1 = bloque(ts + 1800); be = bloque(ts)
        sw = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0), "toBlock": hex(b1), "topics": [SWAP, f["pool"]]}]) or []
        sw = sw[:400]
        with cf.ThreadPoolExecutor(8) as ex:
            txs = list(ex.map(lambda x: rpc("eth_getTransactionByHash", [x["transactionHash"]]), sw))
        # lado: ETH es la moneda 0 si el token es currency1 (dirección mayor); a0 = delta del que hace el swap
        ini = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0 - 3000), "toBlock": hex(b1), "topics": [INIT, f["pool"]]}]) or []
        tok0 = ini and ("0x" + ini[0]["topics"][2][-40:]).lower() == f["contrato"].lower()
        filas = []
        for x, tx in zip(sw, txs):
            d = x["data"][2:]; a0 = s(d[0:64]); a1 = s(d[64:128])
            # el lado ETH es el que no es el token: con ETH nativo (0x0) siempre currency0
            eth = (a1 if tok0 else a0) / 1e18
            compra = eth < 0          # el que hace el swap entrega ETH -> compra token
            filas.append(dict(b=int(x["blockNumber"], 16), quien=(tx or {}).get("from"), compra=compra, eth=abs(eth),
                              despues=int(x["blockNumber"], 16) > be))
        res.append(dict(grupo=grupo, contrato=f["contrato"], motivo=f["motivo"], usd20=f["usd20"], swaps=filas))
        print(grupo, f["contrato"], f["motivo"], len(filas), flush=True)

cnt = collections.Counter()
for r in res:
    if r["grupo"] == "reloj":
        for w in {x["quien"] for x in r["swaps"] if x["quien"]}: cnt[w] += 1
granja = {w for w, n in cnt.items() if n >= 3}
def resumen(G):
    t = collections.Counter()
    for r in G:
        for x in r["swaps"]:
            k = ("despues" if x["despues"] else "antes") + "_" + ("compra" if x["compra"] else "venta") + "_" + ("granja" if x["quien"] in granja else "externo")
            t[k + "_n"] += 1; t[k + "_eth"] += x["eth"]
    return {k: round(v, 4) for k, v in sorted(t.items())}
out = dict(n_granja=len(granja), granja_top=cnt.most_common(15),
           reloj=resumen([r for r in res if r["grupo"] == "reloj"]), otro=resumen([r for r in res if r["grupo"] == "otro"]),
           reloj_tp=resumen([r for r in res if r["grupo"] == "reloj" and r["motivo"] == "tp"]),
           tokens=[dict(grupo=r["grupo"], contrato=r["contrato"], motivo=r["motivo"], usd20=r["usd20"],
                        ext_compra_eth_despues=round(sum(x["eth"] for x in r["swaps"] if x["despues"] and x["compra"] and x["quien"] not in granja), 4),
                        granja_compra_eth_despues=round(sum(x["eth"] for x in r["swaps"] if x["despues"] and x["compra"] and x["quien"] in granja), 4),
                        billeteras=len({x["quien"] for x in r["swaps"]}), swaps=len(r["swaps"])) for r in res])
json.dump(out, open("datos/estudios/fran23/granja2_rh.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "tokens"}, indent=1))
