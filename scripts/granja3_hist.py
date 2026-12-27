"""Granja RH parte 3 HISTORIAL jul-dic (Fran 27-dic: "¿no puedes revisar en el historial?"). Muestra hasta 20 tokens
por mes de la regla minuto 1 granja (nacimiento min x8, datos/estudios/fran23/rh_regla_min1_entradas.tsv). Granja = billetera
en >=3 tokens de la muestra DEL MISMO MES. Salida: datos/estudios/fran23/granja3_hist.json + _resumen.txt
(base: parte 3 en vivo, 27-dic, Fran: "¿corroboraste que otras billeteras vendieran?"). Solo lectura.
Por TOKEN de granja (señal minuto x9): ¿alguna billetera que NO es de la granja compró y después VENDIÓ de verdad?
Si en un token solo vende la granja = posible lista blanca (trampa). Salida: datos/estudios/fran23/granja3_rh.json + _resumen.txt
(texto viejo de la parte 2: (24-dic, Fran: '¿qué está pasando?'). Solo lectura: getLogs/getTransaction.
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
    lo, hi = 1, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi


def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v




import os, random
R = list(csv.DictReader(open("datos/estudios/fran23/rh_regla_min1_entradas.tsv"), delimiter="\t"))
G = collections.defaultdict(list)
for r in R:
    if r["hora_utc_nacimiento"][15] == "8": G[r["hora_utc_nacimiento"][:7]].append(r)
random.seed(27)
M = {m: random.sample(L, min(20, len(L))) for m, L in sorted(G.items())}
def pad(a): return "0x" + "0" * 24 + a.lower()[2:]
res = []
for mes, L in M.items():
    for f in L:
        tn = calendar.timegm(time.strptime(f["hora_utc_nacimiento"], "%Y-%m-%d %H:%M"))
        ts = tn + 120   # señal ~ minuto x9 cerrado (60 s de compra tras nacer en x8)
        bi0 = bloque(tn - 60); bi1 = bloque(tn + 120)
        ini = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(bi0), "toBlock": hex(bi1), "topics": [INIT, None, None, pad(f["contrato"])]}]) or []
        tok0 = False
        if not ini:
            ini = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(bi0), "toBlock": hex(bi1), "topics": [INIT, None, pad(f["contrato"])]}]) or []
            tok0 = True
        if not ini:
            print(mes, f["contrato"], "sin pool", flush=True); continue
        pool = ini[0]["topics"][1]
        b0 = bi0; be = bloque(ts); b1 = bloque(ts + 1800)
        sw = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0), "toBlock": hex(b1), "topics": [SWAP, pool]}]) or []
        sw = sw[:1500]
        with cf.ThreadPoolExecutor(16) as ex:
            txs = list(ex.map(lambda x: rpc("eth_getTransactionByHash", [x["transactionHash"]]), sw))
        filas = []
        for x, tx in zip(sw, txs):
            d = x["data"][2:]; a0 = s(d[0:64]); a1 = s(d[64:128])
            eth = (a1 if tok0 else a0) / 1e18
            filas.append(dict(b=int(x["blockNumber"], 16), quien=((tx or {}).get("from") or "").lower(), compra=eth < 0, eth=abs(eth)))
        res.append(dict(mes=mes, t=f["hora_utc_nacimiento"], contrato=f["contrato"], motivo=f["salida_tp2"], usd20=f["usd20_tp2"], be=be, swaps=filas))
        print(mes, f["contrato"], f["salida_tp2"], len(filas), flush=True)

tok = []
for mes in M:
    RM = [r for r in res if r["mes"] == mes]
    cnt = collections.Counter()
    for r in RM:
        for w in {x["quien"] for x in r["swaps"] if x["quien"]}: cnt[w] += 1
    granja = {w for w, n in cnt.items() if n >= 3}
    for r in RM:
        ext = collections.defaultdict(lambda: {"c": 0, "v": 0, "c_eth": 0.0, "v_eth": 0.0, "b_c": None})
        for x in r["swaps"]:
            if not x["quien"] or x["quien"] in granja: continue
            e = ext[x["quien"]]
            if x["compra"]:
                e["c"] += 1; e["c_eth"] += x["eth"]; e["b_c"] = e["b_c"] or x["b"]
            elif e["b_c"] is not None:
                e["v"] += 1; e["v_eth"] += x["eth"]
        comp = [w for w, e in ext.items() if e["c"]]
        vend = [w for w, e in ext.items() if e["c"] and e["v"]]
        tok.append(dict(mes=mes, n_granja_mes=len(granja), t=r["t"], contrato=r["contrato"], motivo=r["motivo"], usd20=r["usd20"],
                        swaps=len(r["swaps"]), ventas_granja=sum(1 for x in r["swaps"] if not x["compra"] and x["quien"] in granja),
                        ext_compradores=len(comp), ext_vendieron=len(vend),
                        ext_eth_compra=round(sum(ext[w]["c_eth"] for w in comp), 4), ext_eth_venta=round(sum(ext[w]["v_eth"] for w in vend), 4)))
L = [f"Granja RH HISTORIAL: vendedores externos por token (muestra hasta 20 por mes, {len(tok)} tokens con pool)"]
for mes in M:
    g = [t for t in tok if t["mes"] == mes]
    if not g: continue
    cc = [t for t in g if t["ext_compradores"]]; cv = [t for t in g if t["ext_vendieron"]]
    L.append(f"{mes}: {len(g)} tokens | granja {g[0]['n_granja_mes']} billeteras | con comprador externo {len(cc)} | con externo que compró y VENDIÓ {len(cv)} | externos compraron y ninguno vendió {len(cc) - len([t for t in cc if t['ext_vendieron']])}")
cc = [t for t in tok if t["ext_compradores"]]; cv = [t for t in tok if t["ext_vendieron"]]
L.append(f"TOTAL: {len(tok)} tokens | con comprador externo {len(cc)} | con venta externa real {len(cv)} | compraron externos y ninguno vendió {len([t for t in cc if not t['ext_vendieron']])}")
for t in cc:
    if not t["ext_vendieron"]:
        L.append(f"  sin venta externa: {t['t']} {t['contrato']} {t['motivo']} usd20 {t['usd20']} externos {t['ext_compradores']} eth {t['ext_eth_compra']}")
json.dump(dict(tokens=tok, resumen=L), open("datos/estudios/fran23/granja3_hist.json", "w"), indent=1)
open("datos/estudios/fran23/granja3_hist_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
