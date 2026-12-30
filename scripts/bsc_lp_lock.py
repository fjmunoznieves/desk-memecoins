"""30-dic (Fran: ¿el rug avisa antes?). BSC minuto 1, señales del filtro: ¿quién tenía las fichas de liquidez (LP) del par
al momento de nuestra entrada? Clases: quemada (0x0/0xdead), contrato (locker u otro contrato), billetera (EOA: puede retirar).
CRITERIO FIJADO ANTES DE MEDIR: LP "segura" = >=90 % del LP emitido en quemada o contrato. Sirve como filtro si:
(1) la tasa de rug (papel 'rug' en 24 h, y casi cero a 6 min) es claramente menor en "segura" que en "no segura", y
(2) quitar las "no segura" mejora neto y sin top3 en papel s6 de 24-29 dic y en la cotización propia desde 30-dic.
Solo lectura (eth_getLogs / eth_getCode). Salida: datos/estudios/bsc_todo30/lp_lock.json + _resumen.txt"""
import json, os, time, urllib.request, csv, calendar, collections
U = os.environ.get("BSC_RPC_URL", "").strip()
if U and not U.startswith("http"): U = "https://" + U
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
CERO = "0x0000000000000000000000000000000000000000"; DEAD = {"0x000000000000000000000000000000000000dead", CERO}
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
    while b not in BT:
        r = rpc("eth_getBlockByNumber", [hex(b), False])
        if r: BT[b] = int(r["timestamp"], 16)
        else: time.sleep(60)
    return BT[b]
def bloque(ts, lo=None):
    lo, hi = (lo or lat - 2_500_000), lat
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return hi
CODE = {}
def es_contrato(a):
    if a not in CODE: c = rpc("eth_getCode", [a, "latest"]); CODE[a] = bool(c and len(c) > 2)
    return CODE[a]
F = [f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("sombra_filtro") == "si" and f.get("s6_usd20")]
print("filas", len(F), flush=True)
out = []; prev = None; DUE = collections.Counter()
for k, f in enumerate(F):
    ts = calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S")); be = bloque(ts, prev - 200_000 if prev else None); prev = be
    L = rpc("eth_getLogs", [{"address": f["par"], "fromBlock": hex(be - 2400), "toBlock": hex(be), "topics": [TRF]}])
    if L is None: out.append(dict(par=f["par"], err=1)); continue
    bal = collections.defaultdict(int)
    for l in L:
        a = "0x" + l["topics"][1][-40:]; b = "0x" + l["topics"][2][-40:]; v = int(l["data"], 16)
        bal[a] -= v; bal[b] += v
    bal.pop(f["par"].lower(), None)
    tot = sum(v for a, v in bal.items() if v > 0 and a != CERO) + max(bal.get(CERO, 0), 0)
    q = sum(v for a, v in bal.items() if v > 0 and a in DEAD)
    c = sum(v for a, v in bal.items() if v > 0 and a not in DEAD and es_contrato(a))
    e = sum(v for a, v in bal.items() if v > 0 and a not in DEAD and not es_contrato(a))
    tot = q + c + e
    top = max(((a, v) for a, v in bal.items() if v > 0 and a not in DEAD), key=lambda x: x[1], default=("", 0))[0]
    DUE[top] += 1
    o = dict(par=f["par"], tok=f["contrato"], dia=f["t_senal_utc"][:10], motivo=f["motivo"], s6=float(f["s6_usd20"]), s6m=f.get("s6_motivo", ""),
             cot=f.get("cot_usd5", ""), lp_q=round(q / tot, 3) if tot else None, lp_c=round(c / tot, 3) if tot else None, lp_e=round(e / tot, 3) if tot else None,
             n_tr=len(L), lp_top=top)
    out.append(o)
    if k % 25 == 0: print(k, o, flush=True)
json.dump(out, open("datos/estudios/bsc_todo30/lp_lock.json", "w"))
ok = [o for o in out if not o.get("err") and o.get("lp_q") is not None]
def grupo(nom, G):
    if not G: return f"{nom}: 0"
    rug = sum(o["motivo"] == "rug" for o in G); r6 = sum(o["s6"] <= -19.9 for o in G); u = [o["s6"] for o in G]
    s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0
    cu = [float(o["cot"]) for o in G if o["cot"] not in ("", None)]
    return (f"{nom}: n {len(G)} | rug 24 h {rug} ({100*rug/len(G):.0f} %) | casi cero a 6 min {r6} ({100*r6/len(G):.0f} %) | papel s6 neto {sum(u):+.0f} sin top3 {s3:+.0f}"
            + (f" | cotización propia n {len(cu)} neto {sum(cu):+.1f}" if cu else ""))
seg = [o for o in ok if o["lp_q"] + o["lp_c"] >= 0.9]; noseg = [o for o in ok if o["lp_q"] + o["lp_c"] < 0.9]
R = [f"LP al entrar, BSC minuto 1 filtro: {len(out)} señales, con dato {len(ok)}, error {len(out) - len(ok)}",
     grupo("TODAS", ok), grupo("LP SEGURA (>=90 % quemada o en contrato)", seg), grupo("LP NO SEGURA", noseg),
     grupo(" no segura con >=50 % en billetera", [o for o in ok if o["lp_e"] >= 0.5])]
R.append("dueños de LP más repetidos (dirección: señales) — si uno solo tiene casi todas, es la plataforma, no el creador: " + ", ".join(f"{a}:{n}" for a, n in DUE.most_common(5)))
for d in sorted({o["dia"] for o in ok}):
    R.append(f" {d}: segura " + grupo("", [o for o in seg if o["dia"] == d]) + " || no segura " + grupo("", [o for o in noseg if o["dia"] == d]))
open("datos/estudios/bsc_todo30/lp_lock_resumen.txt", "w").write("\n".join(R) + "\n"); print("\n".join(R))
