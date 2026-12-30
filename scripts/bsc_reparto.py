"""30-dic: reparto al lanzar de las señales BSC min1 filtro=si. Busca la transacción que acuñó el token (Transfer desde 0x0)
y mide qué % del suministro fue a billeteras que NO son el par ni la fábrica (posibles holders/snipers del creador), y si la
fábrica es 0x37dc44b6... Criterio fijado antes de mirar: comparar rug vs no rug (s6_motivo) y cotización. Solo lectura."""
import csv, json, time, urllib.request, os, collections
LOGU = ["https://rpc-bsc.48.club", "https://bsc.blockrazor.xyz"]; CALLU = "https://bsc-dataseed.bnbchain.org"
def rpc(m, p, u=None):
    for i in range(6):
        url = u or (LOGU[i % 2] if m == "eth_getLogs" else CALLU)
        try:
            q = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=20))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(0.4)
    return None
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"; Z = "0x" + "0" * 64
FAB = "0x37dc44b63a0a31058a72ab0b5e53e20a1716395e"; MUERTAS = {"0x" + "0" * 40, "0x000000000000000000000000000000000000dead"}
bt = {}
def ts(n):
    if n not in bt: bt[n] = int(rpc("eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)
    return bt[n]
top = int(rpc("eth_blockNumber", []), 16)
def bloque(t):
    lo, hi = top - 2_000_000, top
    while hi - lo > 1:
        m = (lo + hi) // 2
        if ts(m) < t: lo = m
        else: hi = m
    return hi
R = [r for r in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if r["sombra_filtro"] == "si"]
LIM = int(os.environ.get("LIM", "0")) or len(R)
dj = open("datos/estudios/bsc_todo30/reparto_billeteras.jsonl", "w")
out = open("datos/estudios/bsc_todo30/reparto.tsv", "w"); w = csv.writer(out, delimiter="\t")
w.writerow(["t_senal_utc", "contrato", "par", "fin", "fabrica37", "pct_otros", "n_otros", "pct_par", "s6_motivo", "s6_usd20", "cot_usd5"])
for i, r in enumerate(R[-LIM:]):
    tok = r["contrato"].lower(); par = r["par"].lower()
    t = time.mktime(time.strptime(r["t_senal_utc"], "%Y-%m-%d %H:%M:%S")) - time.timezone - 60
    b0 = bloque(t); mint = None
    for a in range(b0 - 200, b0 + 80, 20):
        L = rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a), "toBlock": hex(a + 19), "topics": [TRF, Z]}])
        if L: mint = L[0]; break
    if not mint: w.writerow([r["t_senal_utc"], tok, par, tok[-4:], "?", "", "", "", r["s6_motivo"], r["s6_usd20"], r["cot_usd5"]]); continue
    rc = rpc("eth_getTransactionReceipt", [mint["transactionHash"]]); tx = rpc("eth_getTransactionByHash", [mint["transactionHash"]])
    tot = 0; por = collections.Counter()
    for l in rc["logs"]:
        if l["address"].lower() == tok and l["topics"][0] == TRF and l["topics"][1] == Z:
            v = int(l["data"], 16); tot += v; por["0x" + l["topics"][2][-40:]] += v
    # lo que salió de la fábrica / del creador hacia otras billeteras en la misma tx
    dist = collections.Counter()
    for l in rc["logs"]:
        if l["address"].lower() == tok and l["topics"][0] == TRF and l["topics"][1] != Z:
            dist["0x" + l["topics"][2][-40:]] += int(l["data"], 16)
    dest = dist if dist else por
    sup = tot or 1
    otros = {k: v for k, v in dest.items() if k not in (par, FAB, tok) and k not in MUERTAS}
    dj.write(json.dumps({"tok": tok, "motivo": r["s6_motivo"], "otros": {k: round(100 * v / sup, 3) for k, v in otros.items()}, "creador": tx.get("from")}) + "\n")
    w.writerow([r["t_senal_utc"], tok, par, tok[-4:], "si" if (tx.get("to") or "").lower() == FAB else "no",
                round(100 * sum(otros.values()) / sup, 2), len(otros), round(100 * dest.get(par, 0) / sup, 2), r["s6_motivo"], r["s6_usd20"], r["cot_usd5"]])
    if i % 25 == 0: out.flush(); print(i, flush=True)
out.close(); dj.close()
B = [json.loads(x) for x in open("datos/estudios/bsc_todo30/reparto_billeteras.jsonl")]
frec = collections.Counter(a for b in B for a in b["otros"])
res0 = [f"billeteras distintas {len(frec)} en {len(B)} tokens; en >=50 % de los tokens: {sum(1 for v in frec.values() if v >= len(B) / 2)}; top10 apariciones {[v for _, v in frec.most_common(10)]}"]
D = list(csv.DictReader(open("datos/estudios/bsc_todo30/reparto.tsv"), delimiter="\t"))
res = res0
def g(nom, f):
    x = [d for d in D if f(d)]; s6 = [float(d["s6_usd20"]) for d in x if d["s6_usd20"]]; rug = sum(d["s6_motivo"] == "rug" for d in x)
    res.append(f"{nom}: n {len(x)} rugs {rug} ({100*rug/max(1,len(x)):.0f} %) papel6 20 USD {sum(s6):+.1f}")
ok = [d for d in D if d["pct_otros"] != ""]
res.append(f"halladas {len(ok)}/{len(D)}; fábrica 0x37dc {sum(d['fabrica37']=='si' for d in ok)}")
for lo, hi in ((0, 0.001), (0.001, 5), (5, 15), (15, 30), (30, 101)):
    g(f"reparto a otras billeteras {lo}-{hi} %", lambda d, lo=lo, hi=hi: d["pct_otros"] != "" and lo <= float(d["pct_otros"]) < hi)
g("fábrica 0x37dc", lambda d: d["fabrica37"] == "si"); g("otra fábrica", lambda d: d["fabrica37"] == "no")
open("datos/estudios/bsc_todo30/reparto_resumen.txt", "w").write("\n".join(res) + "\n"); print("\n".join(res))
