"""25-dic: control de realidad del hallazgo BSC 30 días (salida a 6 min). Para una muestra de pares (imp_muestra.json:
par, tok, be = bloque de entrada simulada) baja Transfer del token y Swap del par desde la entrada hasta ~7 min después
(Infura, BSC_RPC_URL) y mide: impuesto de compra y de venta por token, y lo que de verdad cobraron las billeteras que
compraron en los primeros 20 bloques tras la entrada y vendieron dentro de la ventana. Solo lectura."""
import json, os, time, urllib.request, collections, statistics as st
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
WB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
VENT = int(os.environ.get("VENT", 900))
def rpc(m, p):
    for i in range(8):
        try:
            q = urllib.request.Request(U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
            print("err", str(r.get("error"))[:160], flush=True)
        except Exception as e: print("fallo", str(e)[:160], flush=True)
        time.sleep(min(60, 3 * (i + 1) ** 2))
    return None
ad = lambda t: "0x" + t[-40:]
M = json.load(open("datos/estudios/bsc_todo30/imp_muestra.json"))
out = []
for k, s in enumerate(M):
    par, tok, a = s["par"].lower(), s["tok"].lower(), s["be"]
    tr = rpc("eth_getLogs", [{"address": tok, "fromBlock": hex(a - 300), "toBlock": hex(a + VENT), "topics": [TRF]}])
    sw = rpc("eth_getLogs", [{"address": par, "fromBlock": hex(a - 300), "toBlock": hex(a + VENT), "topics": [SWAP]}])
    time.sleep(0.3)
    if tr is None or sw is None: out.append(dict(s, err=1)); continue
    t0 = tok < WB
    TX = collections.defaultdict(lambda: {"t": [], "w": [], "b": 0})
    for l in tr:
        h = l["transactionHash"]; TX[h]["t"].append((ad(l["topics"][1]), ad(l["topics"][2]), int(l["data"], 16))); TX[h]["b"] = int(l["blockNumber"], 16)
    for l in sw:
        d = l["data"][2:]; v = [int(d[i:i + 64], 16) for i in range(0, 256, 64)]
        a0i, a1i, a0o, a1o = v
        win, wout = (a1i, a1o) if t0 else (a0i, a0o)
        h = l["transactionHash"]; TX[h]["w"].append((win, wout)); TX[h]["b"] = int(l["blockNumber"], 16)
    tb, ts = [], []; W = collections.defaultdict(lambda: [None, 0, 0, 0, 0, 0])  # + tokens comprados, tokens vendidos  # primera compra bloque, bnb_in, bnb_out, ventas
    for h, x in TX.items():
        if not x["w"]: continue
        win = sum(w[0] for w in x["w"]); wout = sum(w[1] for w in x["w"])
        if win > 0 and wout == 0:   # compra
            de = [t for t in x["t"] if t[0] == par]
            tot = sum(t[2] for t in de)
            if tot:
                r = max(de, key=lambda t: t[2]); tb.append(1 - r[2] / tot); w = r[1]
                if x["b"] >= a and x["b"] <= a + VENT:
                    q = W[w]
                    if q[0] is None: q[0] = x["b"]
                    q[1] += win / 1e18; q[4] += r[2]
        elif wout > 0 and win == 0:   # venta
            al = [t for t in x["t"] if t[1] == par and t[0] not in (tok, par)]
            if al:
                A = max(al, key=lambda t: t[2])[0]; net = sum(t[2] for t in al if t[0] == A)
                fee = sum(t[2] for t in x["t"] if t[0] == A and t[1] != par)
                if net + fee: ts.append(fee / (net + fee))
                if A in W and x["b"] <= a + VENT: W[A][2] += wout / 1e18; W[A][3] += 1; W[A][5] += net + fee
    tem = [q for q in W.values() if q[0] is not None and q[0] <= a + 20]
    ven = [q for q in tem if q[3] > 0]
    out.append(dict(s, nbuy=len(tb), nsell=len(ts), tb=st.median(tb) if tb else None, ts=st.median(ts) if ts else None,
                    temp=len(tem), temp_vend=len(ven), bnb_in=sum(q[1] for q in ven), bnb_out=sum(q[2] for q in ven),
                    rat=[round(q[2] / q[1], 3) for q in ven if q[1] > 0],
                    bil=[[round(q[1], 4), round(q[2], 4), round(q[5] / q[4], 3) if q[4] else None] for q in tem]))
    if k % 20 == 0: print(k, out[-1], flush=True)
json.dump(out, open("datos/estudios/bsc_todo30/imp_resultado2.json", "w"))
print("hecho", len(out))
