"""27-dic: cobro real de la SOMBRA BSC minuto 1 (filtro ventas>=1 y liq<30 BNB + venta a 6 min), datos/bsc_min1_papel.tsv.
Por cada entrada cerrada: billeteras que compraron en los 20 bloques tras nuestra entrada y vendieron en la ventana (~7 min):
cuánto BNB cobraron de verdad por BNB puesto (incluye impuestos, comisión y deslizamiento reales). Mismo método que bsc_impuesto30.
Criterio FIJADO ANTES de medir: sirve si con el cobro real (20 USD * ratio mediano de esas billeteras - 20, sin costo extra)
el neto > 0, sin top3 > 0 y >= 60 % de los días positivos. Tokens sin billetera que vendiera: se informan aparte (papel y -20).
Salida: datos/estudios/bsc_todo30/cobro_sombra.json + _resumen.txt"""
import json, os, time, urllib.request, collections, statistics as st
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
WB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
VENT = int(os.environ.get("VENT", 900))
TEMPB = int(os.environ.get("TEMPB", 20) or 20)  # 30-dic: bloques tras la entrada para contar billeteras tempranas (variante sombra)
SUF = "" if TEMPB == 20 else f"_t{TEMPB}"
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
import csv, calendar
lat = int(rpc("eth_blockNumber", []), 16); BT = {}
def bts(b):
    if b not in BT: BT[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return BT[b]
def bloque(ts):
    lo, hi = lat - 2_000_000, lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi
F = [f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("sombra_filtro") in ("1", "True", "si", "sí") and f.get("s6_usd20")]
print("filas sombra filtro con s6", len(F), flush=True)
M = []
for f in F:
    ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
    M.append(dict(par=f["par"], tok=f["contrato"], be=bloque(ts), dia=f["t_senal_utc"][:10], s6=float(f["s6_usd20"]), motivo=f.get("s6_motivo", "")))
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
    tem = [q for q in W.values() if q[0] is not None and q[0] <= a + TEMPB]
    ven = [q for q in tem if q[3] > 0]
    out.append(dict(s, nbuy=len(tb), nsell=len(ts), tb=st.median(tb) if tb else None, ts=st.median(ts) if ts else None,
                    temp=len(tem), temp_vend=len(ven), bnb_in=sum(q[1] for q in ven), bnb_out=sum(q[2] for q in ven),
                    rat=[round(q[2] / q[1], 3) for q in ven if q[1] > 0],
                    bil=[[round(q[1], 4), round(q[2], 4), round(q[5] / q[4], 3) if q[4] else None] for q in tem]))
    if k % 20 == 0: print(k, out[-1], flush=True)
json.dump(out, open(f"datos/estudios/bsc_todo30/cobro_sombra{SUF}.json", "w"))
L = [f"Cobro real sombra BSC minuto 1 (filtro + 6 min): {len(out)} entradas | con error RPC {sum(1 for o in out if o.get('err'))}"]
U2 = []; sinv = []
for o in out:
    if o.get("err"): continue
    if o.get("rat"):
        U2.append((o["dia"], 20 * st.median(o["rat"]) - 20, o["s6"]))
    else: sinv.append(o)
if U2:
    u = [x[1] for x in U2]; s3 = sorted(u)[:-3]
    D = collections.defaultdict(float)
    for d, x, _ in U2: D[d] += x
    L.append(f"con billeteras que vendieron: {len(U2)} | ratio mediano de cobro {st.median([20 + x for x in u]) / 20:.3f}x | papel s6 mismos {sum(x[2] for x in U2):+.1f}")
    L.append(f"COBRO REAL: ganancias {sum(x for x in u if x > 0):+.1f} / pérdidas {sum(x for x in u if x < 0):+.1f} | neto {sum(u):+.1f} | sin top3 {sum(s3):+.1f} | días + {sum(1 for v in D.values() if v > 0)}/{len(D)}")
    L.append("por día: " + " | ".join(f"{d} {v:+.1f}" for d, v in sorted(D.items())))
L.append(f"sin billetera que vendiera en 7 min: {len(sinv)} | papel s6 de esas {sum(o['s6'] for o in sinv):+.1f} | si fueran -20: {-20 * len(sinv)}")
open(f"datos/estudios/bsc_todo30/cobro_sombra{SUF}_resumen.txt", "w").write("\n".join(L) + "\n")
print("\n".join(L))
