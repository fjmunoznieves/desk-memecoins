"""Cobro real W-R RH limpia (27-dic, prueba pre-fijada). Para cada token de la sombra W-R RH limpia (149, limpio + venta ok + liq<=50k):
billeteras que compraron en el pool principal entre 60 s antes y 120 s después de nuestra entrada ("pares"). Para cada par:
ETH puesto (WETH hacia el pool en sus compras) y ETH cobrado de verdad (WETH desde el pool en sus ventas) hasta 24 h.
Criterio fijado ANTES de medir: W-R vale para plata solo si (a) cobro real mediano de los pares que vendieron todo >= 0,9x del
múltiplo de papel en esos tokens y (b) neto recalculado con cobro real (6 % costo, rugs -20) > 0 y sin top3 > 0.
v2 (27-dic 19 UTC): solo pools v4 con ETH nativo (la 1.ª pasada por WETH no halló flujos: los pools son v4). Salida: datos/estudios/fran23/wr_cobro*."""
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
WETH = "0xc6911796042b15d7fa4f6cde69e245ddcd3d9c31"
def pad(a): return "0x" + "0" * 24 + a.lower()[2:]
ERR = [0]
def logs(addr, a, z, topics):
    L = rpc("eth_getLogs", [{"address": addr, "fromBlock": hex(a), "toBlock": hex(z), "topics": topics}])
    if L is not None: return L
    if z - a < 200: ERR[0] += 1; return []
    m = (a + z) // 2
    return logs(addr, a, m, topics) + logs(addr, m + 1, z, topics)
def todos(addr, b0, b1, topics):
    out = []; a = b0
    while a <= b1:
        z = min(a + 20000, b1); out += logs(addr, a, z, topics); a = z + 1
    return out
INIT = "0xdd466e674ea557f56295e2d0218a125ea4b4f0f6f3307b95f85e6110838d6438"
SWAP = "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f"
def sgn(h): v = int(h, 16); return v - (1 << 256) if v >> 255 else v
W = [r for r in csv.DictReader(open("datos/wr_rh_sombra.tsv"), delimiter="\t")
     if r["clase"].startswith("limpio") and r["venta"] == "ok" and r["liq"] and float(r["liq"]) <= 50000 and r["usd20"]]
res = []
for r in W:
    tok = r["token"].lower(); te = int(float(r["t_entrada"]))
    bi0 = bloque(te - 10 * 86400); b0 = bloque(te - 60); bw = bloque(te + 120); b1 = bloque(te + 86400)
    # pool v4 con ETH nativo (currency0 = 0x0) y el token como currency1
    ini = todos(PM, bi0, b0, [INIT, None, "0x" + "0" * 64, pad(tok)])
    if not ini:
        res.append(dict(token=tok, sym=r["sym"], usd20=float(r["usd20"]), motivo=r["motivo"], estado="sin_pool_v4_eth")); continue
    best = None
    for x in ini:
        pid = x["topics"][1]
        sw = todos(PM, b0, b1, [SWAP, pid])
        if best is None or len(sw) > len(best[1]): best = (pid, sw)
    pid, sw = best
    import concurrent.futures as cf2
    with cf2.ThreadPoolExecutor(16) as ex:
        txs = list(ex.map(lambda x: rpc("eth_getTransactionByHash", [x["transactionHash"]]), sw))
    E = collections.defaultdict(lambda: dict(eth_in=0.0, eth_out=0.0, tok_c=0, tok_v=0, b_c=None))
    for x, tx in zip(sw, txs):
        w = ((tx or {}).get("from") or "").lower()
        if not w: continue
        d = x["data"][2:]; a0 = sgn(d[0:64]); a1 = sgn(d[64:128]); blk = int(x["blockNumber"], 16)
        if a0 < 0:   # el que hace el swap entrega ETH -> compra
            e = E[w]; e["eth_in"] += -a0 / 1e18; e["tok_c"] += abs(a1); e["b_c"] = e["b_c"] or blk
        elif a0 > 0:
            e = E[w]; e["eth_out"] += a0 / 1e18; e["tok_v"] += abs(a1)
    pares = {w for w, e in E.items() if e["b_c"] is not None and e["b_c"] <= bw}
    pw = [dict(w=w, **{k: v for k, v in E[w].items() if k != "b_c"}) for w in pares if E[w]["eth_in"] > 0]
    res.append(dict(token=tok, sym=r["sym"], usd20=float(r["usd20"]), motivo=r["motivo"], estado="ok" if pw else "sin_pares",
                    pool=pid, swaps=len(sw), pares=pw))
    print(r["sym"], len(sw), len(pw), flush=True)
import statistics as st
ok = [x for x in res if x["estado"] == "ok"]
def ratio_tok(x, todo):
    rs = [p["eth_out"] / p["eth_in"] for p in x["pares"] if (not todo or p["tok_v"] >= 0.95 * p["tok_c"]) and p["eth_in"] > 0 and p["tok_v"] > 0]
    return st.median(rs) if rs else None
L = [f"Cobro real W-R RH limpia (v4 ETH, Swap del PoolManager + tx.from): {len(W)} tokens | con pares {len(ok)} | sin pool v4 ETH {sum(1 for x in res if x['estado']=='sin_pool_v4_eth')} | sin pares {sum(1 for x in res if x['estado']=='sin_pares')} | tramos fallidos {ERR[0]}"]
papel = lambda x: x["usd20"] / 20 / 0.94 + 1 if x["motivo"] != "rug" else 0.0   # múltiplo bruto aproximado de papel
rt = [(x, ratio_tok(x, True)) for x in ok]; rt = [(x, v) for x, v in rt if v is not None]
if rt:
    L.append(f"pares que vendieron todo: tokens {len(rt)} | cobro real mediano {st.median([v for _, v in rt]):.3f}x | papel mediano mismos tokens {st.median([papel(x) for x, _ in rt]):.3f}x")
    sin_venta = sum(1 for x in ok for p in x["pares"] if p["tok_v"] == 0); tot = sum(len(x["pares"]) for x in ok)
    L.append(f"pares sin ninguna venta en 24 h: {sin_venta}/{tot}")
    usd = []
    for x in ok:
        v = ratio_tok(x, False)
        usd.append(-20.0 if x["motivo"] == "rug" else (20 * v * 0.94 - 20 if v is not None else x["usd20"]))
    usd_s = sorted(usd)
    L.append(f"neto recalculado con cobro real (tokens con pares): n {len(usd)} | ganancias {sum(u for u in usd if u > 0):+.1f} / pérdidas {sum(u for u in usd if u < 0):+.1f} | neto {sum(usd):+.1f} | sin top3 {sum(usd_s[:-3]):+.1f} | papel mismos tokens {sum(x['usd20'] for x in ok):+.1f}")
json.dump(dict(resumen=L, tokens=res), open("datos/estudios/fran23/wr_cobro.json", "w"), indent=1)
open("datos/estudios/fran23/wr_cobro_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
