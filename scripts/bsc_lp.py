"""30-dic (Fran): liquidez de BSC minuto 1, señales del filtro, en TRES momentos, con criterios fijados antes de medir:
 1) AL ENTRAR: quién tiene las fichas LP (quemada / contrato / billetera) y el dueño principal. "Segura" = >=90 % quemada o en contrato.
 2) MIENTRAS LA TENÍAMOS (entrada -> 6 min +60 s): WBNB retirado (Burn) / WBNB aportado antes de entrar (Mint). "Rug durante" = >=50 %.
 3) DESPUÉS DE SALIR (7 min -> 60 min): igual, solo para análisis.
Versión liviana (reemplaza bsc_lp_lock y bsc_lp_retiro, que se quedaron sin tiempo por límite de consultas):
bloque por interpolación de una tabla tiempo->bloque y UNA consulta de logs por señal. Guarda avance cada 50.
Solo lectura. Salida: datos/estudios/bsc_todo30/lp.json + lp_resumen.txt"""
import json, os, time, urllib.request, csv, calendar, collections, bisect
U = "https://bsc-dataseed.bnbchain.org"   # 30-dic 23 UTC: Infura agotó su cupo (429); se usan nodos públicos
LOGU = [("https://rpc-bsc.48.club", 40), ("https://bsc.blockrazor.xyz", 20)]
DESPUES = os.environ.get("DESPUES") == "1"
TRF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
MINT = "0x4c209b5fc8ad50758f13e2e1088ba56a560dff690a1c6fef26394f4c03821c4f"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
CERO = "0x" + "0" * 40; DEAD = {CERO, "0x000000000000000000000000000000000000dead"}
N = 0
def rpc(m, p, url=None):
    global N
    for i in range(4):
        N += 1; time.sleep(0.05)
        try:
            q = urllib.request.Request(url or U, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=60))
            if "result" in r: return r["result"]
            print("err", str(r.get("error"))[:120], flush=True)
            if r.get("error", {}).get("code") == -32602: return None  # error de parámetros: reintentar no sirve
        except Exception as e: print("fallo", str(e)[:120], flush=True)
        time.sleep(1 + 2 * i)
    return None
# 1-ene: partes (SHARD/NSHARD), reanuda lo ya guardado en lp_<shard>.json, corta a SEGUNDOS y guarda; RESUMEN_SOLO=1 solo
# rehace lp_resumen.txt juntando lp.json + lp_*.json (sin RPC). El 31-dic la corrida llegó a 650/1451 y no guardó nada
# porque el paso Guardar falló al no existir lp_resumen.txt.
import glob
T_INI = time.time(); SEG = int(os.environ.get("SEGUNDOS", "15000"))
SH, NS = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARD", "1"))
SOLO = os.environ.get("RESUMEN_SOLO") == "1"
F = [f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("sombra_filtro") == "si" and f.get("s6_usd20")]
F = F[SH::NS]
T = [calendar.timegm(time.strptime(f["t_senal_utc"], "%Y-%m-%d %H:%M:%S")) for f in F]
SAL = "datos/estudios/bsc_todo30/lp.json" if NS == 1 else f"datos/estudios/bsc_todo30/lp_{SH}.json"
out = []
if os.path.exists(SAL):
    try: out = [o for o in json.load(open(SAL)) if not o.get("err")]
    except Exception: out = []
HECHOS = {o["par"] for o in out}
print("ya hechos", len(HECHOS), "de", len(F), flush=True)
if SOLO or len(HECHOS) >= len(F): F = []; T = []
lat = int(rpc("eth_blockNumber", []), 16) if F else 0
def ts_de(b):
    r = rpc("eth_getBlockByNumber", [hex(b), False]); return int(r["timestamp"], 16) if r else None
if F: tl = ts_de(lat); b0 = lat - 400_000; t0 = ts_de(b0); bt = (tl - t0) / (lat - b0)
else: tl, bt = 1, 1
tab = []  # tabla tiempo->bloque cada ~6 h dentro del rango de señales
b = lat - int((tl - min(T) + 7200) / bt) if F else lat
while b < lat:
    t = ts_de(b)
    if t: tab.append((t, b))
    b += int(21600 / bt)
tab.append((tl, lat)); tab.sort(); print("tabla", len(tab), "bt", round(bt, 3), flush=True)
if not F: tab = [(0, 0), (1, 1)]
def bloque(ts):
    i = max(1, min(len(tab) - 1, bisect.bisect_left([x[0] for x in tab], ts)))
    (ta, ba), (tb, bb) = tab[i - 1], tab[i]
    return int(ba + (ts - ta) * (bb - ba) / (tb - ta))
CODE = {}
def es_contrato(a):
    if a not in CODE: c = rpc("eth_getCode", [a, "latest"]); CODE[a] = bool(c and len(c) > 2)
    return CODE[a]
for k, (f, ts) in enumerate(zip(F, T)):
    if f["par"] in HECHOS: continue
    if time.time() - T_INI > SEG: print("corte por tiempo en", k, flush=True); break
    try:
        be = bloque(ts); bs = bloque(ts + 420); bf = bloque(ts + 3600)
        t0r = rpc("eth_call", [{"to": f["par"], "data": "0x0dfe1681"}, "latest"]); w0 = bool(t0r) and ("0x" + t0r[-40:]).lower() == WBNB
        L = []  # nodos públicos: tramos de 40 bloques (48.club) o 20 (blockrazor); par creado ~1 min antes de entrar
        fin = bf if DESPUES else bs
        for a in range(be - 300, fin + 1, 40):
            x = rpc("eth_getLogs", [{"address": f["par"], "fromBlock": hex(a), "toBlock": hex(min(a + 39, fin)), "topics": [[TRF, MINT, BURN]]}], LOGU[0][0])
            if x is None:
                x = []
                for a2 in range(a, min(a + 39, fin) + 1, 20):
                    y = rpc("eth_getLogs", [{"address": f["par"], "fromBlock": hex(a2), "toBlock": hex(min(a2 + 19, fin)), "topics": [[TRF, MINT, BURN]]}], LOGU[1][0])
                    if y is None: x = None; break
                    x += y
            if x is None: L = None; break
            L += x
        if L is None: out.append(dict(par=f["par"], err="logs")); continue
        bal = collections.defaultdict(int); ap = rd = rs = 0
        for l in L:
            bn = int(l["blockNumber"], 16); tp = l["topics"][0]
            if tp == TRF and bn <= be:
                a = "0x" + l["topics"][1][-40:]; c = "0x" + l["topics"][2][-40:]; v = int(l["data"], 16); bal[a] -= v; bal[c] += v
            elif tp in (MINT, BURN):
                d = l["data"][2:]; w = int(d[0:64], 16) if w0 else int(d[64:128], 16)
                if tp == MINT and bn <= be: ap += w
                if tp == BURN and be < bn <= bs: rd += w
                if tp == BURN and bs < bn <= bf: rs += w
        bal.pop(f["par"].lower(), None)
        pos = {a: v for a, v in bal.items() if v > 0 and a != CERO}; q = sum(v for a, v in pos.items() if a in DEAD) + max(bal.get(CERO, 0), 0) * 0
        top = max(((a, v) for a, v in pos.items() if a not in DEAD), key=lambda x: x[1], default=("", 0))[0]
        c = sum(v for a, v in pos.items() if a not in DEAD and es_contrato(a)) if pos else 0
        tot = sum(pos.values()); e = tot - q - c
        o = dict(par=f["par"], tok=f["contrato"], dia=f["t_senal_utc"][:10], t=f["t_senal_utc"], motivo=f["motivo"], s6=float(f["s6_usd20"]),
                 cot=f.get("cot_usd5", ""), lp_q=round(q / tot, 3) if tot else None, lp_c=round(c / tot, 3) if tot else None,
                 lp_e=round(e / tot, 3) if tot else None, lp_top=top, aporte_bnb=round(ap / 1e18, 3),
                 ret_durante=round(rd / ap, 3) if ap else None, ret_despues=(round(rs / ap, 3) if ap else None) if DESPUES else None)
    except Exception as ex:
        o = dict(par=f["par"], err=str(ex)[:80])
    out.append(o)
    if k % 20 == 0:
        print(k, N, o, flush=True); json.dump(out, open(SAL, "w"))
if F: json.dump(out, open(SAL, "w"))
TODO = {}
for fn in sorted(glob.glob("datos/estudios/bsc_todo30/lp*.json")):
    try:
        for o in json.load(open(fn)):
            if not o.get("err"): TODO[o["par"]] = o
    except Exception: pass
ok = [o for o in TODO.values() if o.get("lp_q") is not None]
N_TOT = len([f for f in csv.DictReader(open("datos/bsc_min1_papel.tsv"), delimiter="\t") if f.get("sombra_filtro") == "si" and f.get("s6_usd20")])
def g(nom, G):
    if not G: return f"{nom}: n 0"
    u = [o["s6"] for o in G]; s3 = sum(sorted(u)[:-3]) if len(u) > 3 else sum(u)
    rug = sum(o["motivo"] == "rug" for o in G); cz = sum(o["s6"] <= -10 for o in G)
    return f"{nom}: n {len(G)} | pierden (s6<=-10) {cz} | rug 24 h {rug} | papel s6 +{sum(x for x in u if x > 0):.0f} / {sum(x for x in u if x < 0):.0f} neto {sum(u):+.0f} sin top3 {s3:+.0f}"
DUE = collections.Counter(o["lp_top"] for o in ok)
R = [f"LIQUIDEZ BSC minuto 1 (filtro): señales {N_TOT}, con dato {len(ok)} ({len(ok) / max(1, N_TOT):.0%}; el resto sin leer todavía), consultas este turno {N}",
     "1) AL ENTRAR:", "  " + g("LP segura (>=90 % quemada o en contrato)", [o for o in ok if o["lp_q"] + o["lp_c"] >= 0.9]),
     "  " + g("LP no segura", [o for o in ok if o["lp_q"] + o["lp_c"] < 0.9]),
     "  dueños de LP más repetidos (si uno tiene casi todas = plataforma, no creador): " + ", ".join(f"{a}:{n}" for a, n in DUE.most_common(5))]
d = [o for o in ok if o["ret_durante"] is not None]
R += ["2) MIENTRAS LA TENÍAMOS (entrada a 6 min):", "  " + g("rug durante (retiro >=50 %)", [o for o in d if o["ret_durante"] >= 0.5]),
      "  " + g("retiro parcial 10-50 %", [o for o in d if 0.1 <= o["ret_durante"] < 0.5]), "  " + g("sin retiro (<10 %)", [o for o in d if o["ret_durante"] < 0.1])]
P = [o for o in d if o["s6"] <= -10]
R.append(f"  de las {len(P)} que pierden: rug durante {sum(o['ret_durante'] >= 0.5 for o in P)} | parcial {sum(0.1 <= o['ret_durante'] < 0.5 for o in P)} | mercado (sin retiro) {sum(o['ret_durante'] < 0.1 for o in P)}")
R += ["3) DESPUÉS DE SALIR (7 a 60 min), solo análisis:", "  " + g("rug después", [o for o in d if (o["ret_despues"] or 0) >= 0.5]), "  " + g("sin rug después", [o for o in d if (o["ret_despues"] or 0) < 0.5])]
c = [o for o in d if o["cot"] not in ("", None)]
for o in c:
    if float(o["cot"]) < 0: R.append(f"  cot pierde {o['t']} {o['tok']} cot {o['cot']} ret_durante {o['ret_durante']} lp_top {o['lp_top']}")
for dd in sorted({o["dia"] for o in d}):
    D = [o for o in d if o["dia"] == dd]; PP = [o for o in D if o["s6"] <= -10]
    R.append(f" {dd}: n {len(D)} pierden {len(PP)} rug durante {sum(o['ret_durante'] >= 0.5 for o in PP)} mercado {sum(o['ret_durante'] < 0.1 for o in PP)} | LP segura {sum(o['lp_q'] + o['lp_c'] >= 0.9 for o in D)}")
open("datos/estudios/bsc_todo30/lp_resumen.txt", "w").write("\n".join(R) + "\n"); print("\n".join(R))
