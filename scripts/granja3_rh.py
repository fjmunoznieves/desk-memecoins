"""Granja RH parte 3 (27-dic, Fran: "¿corroboraste que otras billeteras vendieran?"). Solo lectura.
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
    lo, hi = lat - 3_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi


def s(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v



import os
N = int(os.environ.get("N", "100"))
F = [f for f in csv.DictReader(open("datos/rh_min1_papel.tsv"), delimiter="\t") if f["estado"] == "cerrada" and f["t_senal_utc"][15] == "9"][-N:]
res = []
for f in F:
    ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    b0 = bloque(ts - 240); b1 = bloque(ts + 1800); be = bloque(ts)
    sw = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0), "toBlock": hex(b1), "topics": [SWAP, f["pool"]]}]) or []
    sw = sw[:1500]
    with cf.ThreadPoolExecutor(16) as ex:
        txs = list(ex.map(lambda x: rpc("eth_getTransactionByHash", [x["transactionHash"]]), sw))
    ini = rpc("eth_getLogs", [{"address": PM, "fromBlock": hex(b0 - 3000), "toBlock": hex(b1), "topics": [INIT, f["pool"]]}]) or []
    tok0 = ini and ("0x" + ini[0]["topics"][2][-40:]).lower() == f["contrato"].lower()
    filas = []
    for x, tx in zip(sw, txs):
        d = x["data"][2:]; a0 = s(d[0:64]); a1 = s(d[64:128])
        eth = (a1 if tok0 else a0) / 1e18
        filas.append(dict(b=int(x["blockNumber"], 16), quien=((tx or {}).get("from") or "").lower(), compra=eth < 0, eth=abs(eth)))
    res.append(dict(t=f["t_senal_utc"], contrato=f["contrato"], motivo=f["motivo"], usd20=f["usd20"], be=be, swaps=filas))
    print(f["t_senal_utc"], f["contrato"], f["motivo"], len(filas), flush=True)

cnt = collections.Counter()
for r in res:
    for w in {x["quien"] for x in r["swaps"] if x["quien"]}: cnt[w] += 1
granja = {w for w, n in cnt.items() if n >= 3}
tok = []
for r in res:
    ext = collections.defaultdict(lambda: {"c": 0, "v": 0, "c_eth": 0.0, "v_eth": 0.0, "b_c": None})
    for x in r["swaps"]:
        if not x["quien"] or x["quien"] in granja: continue
        e = ext[x["quien"]]
        if x["compra"]:
            e["c"] += 1; e["c_eth"] += x["eth"]; e["b_c"] = e["b_c"] or x["b"]
        elif e["b_c"] is not None:   # vendió después de haber comprado (venta real confirmada)
            e["v"] += 1; e["v_eth"] += x["eth"]
    compradores = [w for w, e in ext.items() if e["c"]]
    vend = [w for w, e in ext.items() if e["c"] and e["v"]]
    vend_desp = [w for w in vend if any((not x["compra"]) and x["quien"] == w and x["b"] > r["be"] for x in r["swaps"])]
    gv = sum(1 for x in r["swaps"] if not x["compra"] and x["quien"] in granja)
    tok.append(dict(t=r["t"], contrato=r["contrato"], motivo=r["motivo"], usd20=r["usd20"], swaps=len(r["swaps"]),
                    ventas_granja=gv, ext_compradores=len(compradores), ext_vendieron=len(vend),
                    ext_vendieron_tras_entrada=len(vend_desp),
                    ext_eth_compra=round(sum(ext[w]["c_eth"] for w in compradores), 4),
                    ext_eth_venta=round(sum(ext[w]["v_eth"] for w in vend), 4)))
n = len(tok)
con_c = [t for t in tok if t["ext_compradores"]]
con_v = [t for t in tok if t["ext_vendieron"]]
solo_granja = [t for t in con_c if not t["ext_vendieron"]]
L = [f"Granja RH parte 3: vendedores externos por token ({n} señales minuto x9, {tok[0]['t'] if tok else ''} a {tok[-1]['t'] if tok else ''})",
     f"billeteras granja (>=3 tokens de la muestra): {len(granja)}",
     f"tokens con algún comprador externo: {len(con_c)}/{n}",
     f"tokens donde al menos 1 externo compró y VENDIÓ de verdad: {len(con_v)}/{n}",
     f"tokens con compradores externos y NINGUNO vendió (posible lista blanca): {len(solo_granja)}"]
for t in solo_granja:
    L.append(f"  {t['t']} {t['contrato']} motivo {t['motivo']} usd20 {t['usd20']} externos compradores {t['ext_compradores']} eth {t['ext_eth_compra']}")
for m in ("tp", "rug", "piso"):
    g = [t for t in tok if t["motivo"] == m]
    if g: L.append(f"motivo {m}: {len(g)} tokens, con venta externa {sum(1 for t in g if t['ext_vendieron'])}")
json.dump(dict(n_granja=len(granja), tokens=tok, resumen=L), open("datos/estudios/fran23/granja3_rh.json", "w"), indent=1)
open("datos/estudios/fran23/granja3_rh_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
