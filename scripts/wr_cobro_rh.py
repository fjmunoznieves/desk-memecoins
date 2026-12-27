"""Cobro real W-R RH limpia (27-dic, prueba pre-fijada). Para cada token de la sombra W-R RH limpia (149, limpio + venta ok + liq<=50k):
billeteras que compraron en el pool principal entre 60 s antes y 120 s después de nuestra entrada ("pares"). Para cada par:
ETH puesto (WETH hacia el pool en sus compras) y ETH cobrado de verdad (WETH desde el pool en sus ventas) hasta 24 h.
Criterio fijado ANTES de medir: W-R vale para plata solo si (a) cobro real mediano de los pares que vendieron todo >= 0,9x del
múltiplo de papel en esos tokens y (b) neto recalculado con cobro real (6 % costo, rugs -20) > 0 y sin top3 > 0.
Solo pools con WETH (v2/v3). Salida: datos/estudios/fran23/wr_cobro*."""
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
W = [r for r in csv.DictReader(open("datos/wr_rh_sombra.tsv"), delimiter="\t")
     if r["clase"].startswith("limpio") and r["venta"] == "ok" and r["liq"] and float(r["liq"]) <= 50000 and r["usd20"]]
res = []
for r in W:
    tok = r["token"].lower(); te = int(float(r["t_entrada"]))
    b0 = bloque(te - 60); bw = bloque(te + 120); b1 = bloque(te + 86400)
    T = todos(tok, b0, b1, [TR])
    cnt = collections.Counter()
    for x in T:
        for w in ("0x" + x["topics"][1][-40:], "0x" + x["topics"][2][-40:]):
            if w != "0x" + "0" * 40: cnt[w] += 1
    if not cnt: res.append(dict(token=tok, sym=r["sym"], usd20=float(r["usd20"]), motivo=r["motivo"], estado="sin_transfer")); continue
    pool = cnt.most_common(1)[0][0]
    pares = {"0x" + x["topics"][2][-40:] for x in T if "0x" + x["topics"][1][-40:] == pool and int(x["blockNumber"], 16) <= bw}
    pares.discard(pool)
    # WETH del pool: hacia el pool = compra; desde el pool = venta. Se asigna por tx al par que movió el token en esa tx
    wi = todos(WETH, b0, b1, [TR, None, pad(pool)]); wo = todos(WETH, b0, b1, [TR, pad(pool)])
    tx_par = {}
    for x in T:
        a = "0x" + x["topics"][1][-40:]; b = "0x" + x["topics"][2][-40:]
        if a == pool and b in pares: tx_par[x["transactionHash"]] = (b, "c", int(x["data"], 16))
        if b == pool and a in pares: tx_par[x["transactionHash"]] = (a, "v", int(x["data"], 16))
    E = collections.defaultdict(lambda: dict(eth_in=0, eth_out=0, tok_c=0, tok_v=0))
    for x in wi:
        h = x["transactionHash"]
        if h in tx_par and tx_par[h][1] == "c": E[tx_par[h][0]]["eth_in"] += int(x["data"], 16) / 1e18
    for x in wo:
        h = x["transactionHash"]
        if h in tx_par and tx_par[h][1] == "v": E[tx_par[h][0]]["eth_out"] += int(x["data"], 16) / 1e18
    for h, (w, k, q) in tx_par.items():
        E[w]["tok_c" if k == "c" else "tok_v"] += q
    pw = [dict(w=w, **e) for w, e in E.items() if e["eth_in"] > 0]
    res.append(dict(token=tok, sym=r["sym"], usd20=float(r["usd20"]), motivo=r["motivo"], estado="ok" if pw else "sin_pares_weth",
                    pool=pool, pares=pw))
    print(r["sym"], len(pares), len(pw), flush=True)
import statistics as st
ok = [x for x in res if x["estado"] == "ok"]
def ratio_tok(x, todo):
    rs = [p["eth_out"] / p["eth_in"] for p in x["pares"] if (not todo or p["tok_v"] >= 0.95 * p["tok_c"]) and p["eth_in"] > 0 and p["tok_v"] > 0]
    return st.median(rs) if rs else None
L = [f"Cobro real W-R RH limpia: {len(W)} tokens | con pares WETH {len(ok)} | sin transfer {sum(1 for x in res if x['estado']=='sin_transfer')} | sin pares WETH {sum(1 for x in res if x['estado']=='sin_pares_weth')} | tramos fallidos {ERR[0]}"]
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
