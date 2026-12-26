"""26-dic mejora W-R BSC (PHVA): rasgos de la cadena en los 30 min antes de cada entrada W-R BSC (Swap del par V2 PancakeSwap):
compras/ventas, BNB que entra/sale, compradores distintos, mayor compra. Infura BSC_RPC_URL. Solo lectura, paper."""
import csv, json, os, time, urllib.request, collections
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
WB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
def rpc(m, p):
    for i in range(6):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
            print("err", str(r.get("error"))[:160], flush=True)
        except Exception as e: print("fallo", str(e)[:160], flush=True)
        time.sleep(3 * (i + 1))
    return None
TS = {}
def bts(b):
    if b not in TS: TS[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return TS[b]
ult = int(rpc("eth_blockNumber", []), 16)
def bloque(t):
    lo, hi = ult - 4_000_000, ult
    while hi - lo > 1:
        m = (lo + hi) // 2
        if bts(m) <= t: lo = m
        else: hi = m
    return lo
out = []; vistos = set()
for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t"):
    if r["cadena"].lower() != "bsc" or not r["t_entrada"] or not r["pool"] or r["token"] in vistos: continue
    vistos.add(r["token"]); te = int(r["t_entrada"]); par = r["pool"].lower(); tok = r["token"].lower()
    b1 = bloque(te); b0 = bloque(te - 1800)
    L = rpc("eth_getLogs", [{"address": par, "fromBlock": hex(b0), "toBlock": hex(b1), "topics": [SWAP]}])
    if L is None: out.append(dict(token=r["token"], err=1)); continue
    t0 = tok < WB; ev = []
    for l in L:
        d = l["data"][2:]; v = [int(d[i:i + 64], 16) for i in range(0, 256, 64)]
        a0i, a1i, a0o, a1o = v; win, wout = (a1i, a1o) if t0 else (a0i, a0o)
        ev.append((int(l["blockNumber"], 16), win / 1e18, wout / 1e18, "0x" + l["topics"][2][-40:], l["transactionHash"]))
    def ventana(bmin):
        E = [e for e in ev if e[0] >= bmin]
        B = [e for e in E if e[1] > 0 and e[2] == 0]; S = [e for e in E if e[2] > 0 and e[1] == 0]
        return dict(nb=len(B), ns=len(S), bnb_in=sum(e[1] for e in B), bnb_out=sum(e[2] for e in S), compradores=len({e[3] for e in B}), txs=len({e[4] for e in E}), max_buy=max([e[1] for e in B], default=0))
    b5 = bloque(te - 300)
    out.append(dict(token=r["token"], te=te, b0=b0, b1=b1, n=len(ev), w30=ventana(b0), w5=ventana(b5), ult_swap_s=(te - bts(max(e[0] for e in ev))) if ev else None))
    print(len(out), r["sym"], len(ev), flush=True)
os.makedirs("datos/estudios/wr_mejora", exist_ok=True)
json.dump(out, open("datos/estudios/wr_mejora/bsc_cadena.json", "w"))
print("listo", len(out), "con swaps", sum(1 for o in out if o.get("n")))
