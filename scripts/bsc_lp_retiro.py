"""30-dic (Fran: ¿las pérdidas fueron rug o mercado, MIENTRAS teníamos la moneda?). BSC minuto 1, señales del filtro.
Para cada señal: WBNB aportado al par antes de entrar (eventos Mint) y WBNB retirado (eventos Burn) entre la entrada y
la salida a 6 min (+60 s de margen). CRITERIO FIJADO ANTES DE MEDIR: "rug durante" = retiro >=50 % del WBNB aportado.
Pérdida = s6_usd20 <= -10. Solo lectura. Salida: datos/estudios/bsc_todo30/lp_retiro.json + _resumen.txt"""
import json, os, time, urllib.request, csv, calendar
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
MINT = "0x4c209b5fc8ad50758f13e2e1088ba56a560dff690a1c6fef26394f4c03821c4f"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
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
lat = int(rpc("eth_blockNumber", []), 16); BT = {}
def bts(b):
    if b not in BT: BT[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
    return BT[b]
def bloque(ts, lo=None):
    lo, hi = (lo or lat - 2_500_000), lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi
F = [f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("sombra_filtro") == "si" and f.get("s6_usd20")]
print("filas", len(F), flush=True)
out = []; prev = None
for k, f in enumerate(F):
    try:
        ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S"))
        be = bloque(ts, prev - 200_000 if prev else None); prev = be; bs = bloque(ts + 420, be - 1)
        t0 = rpc("eth_call", [{"to": f["par"], "data": "0x0dfe1681"}, "latest"])
        w0 = ("0x" + t0[-40:]).lower() == WBNB
        L = rpc("eth_getLogs", [{"address": f["par"], "fromBlock": hex(be - 2400), "toBlock": hex(bs), "topics": [[MINT, BURN]]}])
        if L is None: out.append(dict(par=f["par"], err=1)); continue
        ap = re = 0
        for l in L:
            d = l["data"][2:]; a0 = int(d[0:64], 16); a1 = int(d[64:128], 16); w = a0 if w0 else a1; b = int(l["blockNumber"], 16)
            if l["topics"][0] == MINT and b <= be: ap += w
            if l["topics"][0] == BURN and be <= b <= bs: re += w
        o = dict(par=f["par"], tok=f["contrato"], dia=f["t_senal_utc"][:10], motivo=f["motivo"], s6=float(f["s6_usd20"]), cot=f.get("cot_usd5", ""),
                 aporte_bnb=round(ap / 1e18, 4), retiro_bnb=round(re / 1e18, 4), retiro_pct=round(re / ap, 3) if ap else None)
    except Exception as e:
        o = dict(par=f["par"], err=str(e)[:80])
    out.append(o)
    if k % 50 == 0: print(k, o, flush=True)
json.dump(out, open("datos/estudios/bsc_todo30/lp_retiro.json", "w"))
ok = [o for o in out if not o.get("err") and o.get("retiro_pct") is not None]
rug = [o for o in ok if o["retiro_pct"] >= 0.5]; per = [o for o in ok if o["s6"] <= -10]
R = [f"Retiro de liquidez MIENTRAS teníamos la moneda (entrada → 6 min), BSC minuto 1 filtro: {len(out)} señales, con dato {len(ok)}",
     f"Con retiro >=50 % (rug durante): {len(rug)} | papel s6 neto {sum(o['s6'] for o in rug):+.0f}",
     f"Pérdidas (s6 <= -10): {len(per)} | de ellas con rug durante {sum(o['retiro_pct'] >= 0.5 for o in per)} | con retiro parcial 10-50 % {sum(0.1 <= o['retiro_pct'] < 0.5 for o in per)} | sin retiro (mercado) {sum(o['retiro_pct'] < 0.1 for o in per)}",
     f"Ganadoras (s6 > 0) con rug durante: {sum(o['retiro_pct'] >= 0.5 and o['s6'] > 0 for o in ok)}"]
c = [o for o in ok if o["cot"] not in ("", None)]
if c:
    pc = [o for o in c if float(o["cot"]) < 0]
    R.append(f"Cotización propia: {len(c)} | pierden {len(pc)}: rug durante {sum(o['retiro_pct'] >= 0.5 for o in pc)}, parcial {sum(0.1 <= o['retiro_pct'] < 0.5 for o in pc)}, mercado {sum(o['retiro_pct'] < 0.1 for o in pc)}")
    for o in pc: R.append(f"  {o['tok']} cot {o['cot']} aporte {o['aporte_bnb']} BNB retiro {o['retiro_bnb']} ({o['retiro_pct']})")
for d in sorted({o["dia"] for o in ok}):
    D = [o for o in ok if o["dia"] == d]; P = [o for o in D if o["s6"] <= -10]
    R.append(f" {d}: n {len(D)} pérdidas {len(P)} rug durante {sum(o['retiro_pct'] >= 0.5 for o in P)} mercado {sum(o['retiro_pct'] < 0.1 for o in P)}")
open("datos/estudios/bsc_todo30/lp_retiro_resumen.txt", "w").write("\n".join(R) + "\n"); print("\n".join(R))
