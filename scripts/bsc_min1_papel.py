"""Regla BSC minuto 1 EN PAPEL (Fran OK 24-dic 17:08 UTC). Regla medida en historial bsc180 (26-jun -> 17-dic):
tokens honestos (código sin trampa, no actualizable, dueño renunciado o sin función) con >=5 compras en el primer
minuto desde el primer Sync del par -> compra en el swap siguiente; TP x2 / piso -50; rug (Burn con liquidez <20 % de
la de entrada) = -20; a las 24 h al último precio. Historial: n145 69 %, con 12 % de costo +1.091, mitades +538/+553.
SOLO PAPEL: no compra, no firma, no usa llaves. Lee PancakeSwap V2 (pares contra WBNB) cada ~3 s.
Costo supuesto 12 % ida y vuelta (impuestos/desliz BSC); también se guarda el múltiplo bruto.
Estado entre turnos: datos/bsc_min1_estado.json. Registro: datos/bsc_min1_papel.tsv y resumen.
1-ene-2027 FILTRO ANTI-RUG (scripts/filtro_rug.py) antes de cada entrada: columnas filtro_rug (motivo o "pasa") y filtro_det.
La regla entra SOLO si filtro_rug = pasa; las rechazadas se siguen en sombra (mismas columnas de resultado) para medir lo evitado.
No cambia TP / piso / rug / 24 h.
"""
import json, os, re, time, urllib.request, csv
from bsc_cotiza import cot_compra, cot_venta, _slot   # 30-dic: cotización en papel de NUESTRA compra/venta (sin firmar)
import filtro_rug as FR   # 1-ene: filtro anti-rug antes de entrar
COT_USD = float(os.environ.get("COT_USD", "5"))
FAB = "0xca143ce32fe78f1f7019d7d551a6402fc5350c73"
PCRE = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
LOGS = [("https://rpc-bsc.48.club", 40), ("https://bsc.blockrazor.xyz", 20)]
CALL = ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.defibit.io"]
MIN = float(os.environ.get("MINUTOS", "58")); COSTO = 0.12
EST = "datos/bsc_min1_estado.json"; TSV = "datos/bsc_min1_papel.tsv"; RES = "datos/bsc_min1_resumen.txt"
MARCAS = (b"Token is frozen", b"Blocked DEX", bytes.fromhex("6316503bfe"))
COLS = ["t_senal_utc", "contrato", "par", "compras_60s", "ventas_60s", "subida_60s", "liq_bnb", "p_entrada", "estado",
        "mult", "usd20", "t_salida_utc", "motivo", "dexscreener", "sim_venta",
        "sombra_filtro", "s6_mult", "s6_usd20", "s6_motivo", "camino_min",
        "cot_ratio", "cot_usd5", "cot_det", "filtro_rug", "filtro_det"]   # 30-dic: cotización propia (compra al entrar, venta a 6 min o al cierre si antes)   # sombra 24-dic: filtro ventas>=1 y liq<30 BNB; salida a 6 min; precio por minuto
malos = {}


def _post(u, m, p, to=20):
    q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                               headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
    return json.load(urllib.request.urlopen(q, timeout=to))


def call(m, p):
    for i in range(6):
        try:
            r = _post(CALL[i % len(CALL)], m, p)
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(0.5 * (i + 1))
    return None


def logs(a, b, filt):
    """getLogs con el primer nodo que responda; devuelve (lista o None, nodo)."""
    for u, mx in sorted(LOGS, key=lambda x: malos.get(x[0], 0)):
        if b - a + 1 > mx: continue
        try:
            r = _post(u, "eth_getLogs", [dict(filt, fromBlock=hex(a), toBlock=hex(b))])
            if "result" in r: return r["result"], u
            malos[u] = malos.get(u, 0) + 1
            if malos[u] <= 3: print("rpc error", u, str(r.get("error"))[:160], flush=True)
        except Exception as e:
            malos[u] = malos.get(u, 0) + 1
            if malos[u] <= 3: print("rpc fallo", u, str(e)[:120], flush=True)
    return None, None


def contrato_ok(t):
    c = call("eth_getCode", [t, "latest"])
    if not c or len(c) <= 2: return False, "sin_codigo"
    m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", c)
    if m: c = call("eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
    b = bytes.fromhex(c[2:])
    if any(x in b for x in MARCAS): return False, "trampa"
    for slot in ("0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"):
        if int(call("eth_getStorageAt", [t, slot, "latest"]) or "0x0", 16): return False, "actualizable"
    o = call("eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
    if isinstance(o, str) and len(o) >= 66 and int(o[-40:], 16) not in (0, 0xdead): return False, "dueno_activo"
    return True, "limpio"


def sim_venta(tok, par):
    """Solo registro: ¿un tenedor puede transferir tokens al par? (eth_call sin override: usa el saldo del propio par
    como remitente simulado). ok / falla:<motivo> / error."""
    try:
        bal = call("eth_call", [{"to": tok, "data": "0x70a08231" + par[2:].rjust(64, "0")}, "latest"])
        amt = max(int(bal, 16) // 1000, 1) if bal and len(bal) > 2 else 0
        if not amt: return "sin_saldo"
        d = "0xa9059cbb" + "000000000000000000000000000000000000dEaD".lower().rjust(64, "0") + hex(amt)[2:].rjust(64, "0")
        r = _post(CALL[0], "eth_call", [{"from": par, "to": tok, "data": d}, "latest"])
        if r.get("error"): return "falla:" + str(r["error"].get("message", ""))[:40].replace("\t", " ")
        x = r.get("result")
        return "ok" if (not x or x == "0x" or int(x, 16) == 1) else "falla:devuelve_false"
    except Exception as e: return "error:" + str(e)[:30]


est = json.load(open(EST)) if os.path.exists(EST) else {"pares": {}, "pos": {}}
pares, pos = est["pares"], est["pos"]
filas = list(csv.DictReader(open(TSV), delimiter="\t")) if os.path.exists(TSV) else []
lat = int(call("eth_blockNumber", []), 16); ult = int(est.get("ult", lat - 5))
saltados = 0
if lat - ult > 200: saltados += lat - ult - 20; ult = lat - 20      # los nodos gratis solo sirven ~250 bloques
FIN = time.time() + MIN * 60; n_ev = 0; n_new = 0; n_err = 0; n_sync = 0
hhmm = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t))


def bnb_usd():
    r = call("eth_call", [{"to": "0x16b9a82891338f9ba80e2d6970fdda79d1eb0dae", "data": "0x0902f1ac"}, "latest"])
    try: return int(r[2:66], 16) / int(r[66:130], 16)          # token0 USDT, token1 WBNB
    except Exception: return None


def cotizar_compra(par, q, tok):
    if not BNBUSD: q["cdet"] = "sin_precio_bnb"; return
    wei = int(COT_USD / BNBUSD * 1e18); t, e = cot_compra(tok, wei)
    q["cw"] = wei; q["ctok"] = tok
    if t: q["ct"] = t; _slot(tok.lower())
    else: q["cdet"] = e


def cotizar_venta(par, q):
    w, e = cot_venta(q["ctok"], q["ct"])
    if w is None: q["c6"] = 0.0 if str(e).startswith("VENTA_FALLA") else ""; q["cdet"] = e
    else: q["c6"] = round(w / q["cw"], 4); q["cdet"] = "ok"


def usd(mult, motivo): return round(-20.0 if motivo == "rug" else mult * 20 * (1 - COSTO) - 20, 2)


def camino(q): return ",".join(f"{k}:{v}" for k, v in sorted(q.get("cam", {}).items(), key=lambda kv: int(kv[0])))


def cerrar(par, mult, motivo, t):
    u = usd(mult, motivo); q = pos.get(par, {})
    if q.get("ct") and "c6" not in q:
        try: cotizar_venta(par, q)
        except Exception as e: q["c6"] = ""; q["cdet"] = "error:" + str(e)[:40]
    s6m, s6r = q.get("s6") or (mult, motivo)          # sombra: si cerró antes de 6 min, igual que la regla
    for f in filas:
        if f["par"] == par and f["estado"] == "abierta":
            f.update(estado="cerrada", mult=round(mult, 3), usd20=u, t_salida_utc=hhmm(t), motivo=motivo,
                     s6_mult=round(s6m, 3), s6_usd20=usd(s6m, s6r), s6_motivo=s6r, camino_min=camino(q),
                     cot_ratio=q.get("c6", ""), cot_usd5=(round(COT_USD * q["c6"] - COT_USD, 2) if isinstance(q.get("c6"), float) else ""),
                     cot_det=q.get("cdet", ""))
    pos.pop(par, None)


CONTEO = FR.Conteo("bsc"); RPCF = FR.rpc_de(CALL)


def filtro(par, p):
    """Filtro anti-rug con las compras/ventas del 1.er minuto (tx.from / tx.to), creador del par y liquidez."""
    try:
        cre = FR.txs(RPCF, [p.get("ctx")]).get(p.get("ctx"), (None,))[0] if p.get("ctx") else None
        comp, ven = FR.compras_de(RPCF, [tuple(b) for b in p.get("bh", [])], [tuple(v) for v in p.get("sh", [])])
        if comp is None: return "sin_dato", "no se leyeron las transacciones del minuto 1"
        m, d = FR.evaluar(comp, CONTEO, "bsc", p["tok"], creador=cre, ventas=ven, liq_max=p.get("lmax"), liq_ahora=p.get("liq"),
                          aportado=p.get("lmax"), retirado=p.get("ret"))
        CONTEO.sumar(p["tok"], [c[0] for c in comp])
        return m, d
    except Exception as e: return "sin_dato", "error " + str(e)[:60]
    finally: p["bh"] = []; p["sh"] = []


BNBUSD = bnb_usd(); print("BNB USD", BNBUSD, flush=True)
while time.time() < FIN:
    t0 = time.time()
    lat = int(call("eth_blockNumber", []) or hex(ult), 16)
    if lat - ult > 200: saltados += lat - ult - 20; ult = lat - 20
    if lat > ult:
        a, b = ult + 1, min(lat, ult + 20)
        L1, _ = logs(a, b, {"address": FAB, "topics": [PCRE]})
        L2, _ = logs(a, b, {"topics": [[SYNC, BURN]]})
        if L1 is None or L2 is None: n_err += 1; time.sleep(2); continue
        ahora = time.time()
        for x in L1:
            t0_ = "0x" + x["topics"][1][-40:]; t1_ = "0x" + x["topics"][2][-40:]; par = "0x" + x["data"][26:66]
            if WBNB not in (t0_.lower(), t1_.lower()): continue
            tok = t1_ if t0_.lower() == WBNB else t0_
            pares[par.lower()] = dict(tok=tok, es0=(tok.lower() == t0_.lower()), visto=ahora, nb=0, ns=0, dec=False, burn=False,
                                      ctx=x.get("transactionHash"), bh=[], sh=[], lmax=0.0, ret=0.0)
            n_new += 1
        for x in L2:
            par = x["address"].lower(); p = pares.get(par)
            if not p: continue
            n_ev += 1
            if x["topics"][0] == BURN:
                p["burn"] = True
                try:   # filtro anti-rug: WBNB retirado (Burn: amount0, amount1)
                    _d = x["data"][2:]; p["ret"] = p.get("ret", 0.0) + int(_d[64:128] if p["es0"] else _d[0:64], 16) / 1e18
                except Exception: pass
                if par in pos and pos[par].get("abierta") and pos[par].get("liq_ult", 1) < 0.2 * pos[par]["liq_e"]:
                    cerrar(par, 0, "rug", ahora)
                p["burn_t"] = ahora
                continue
            d = x["data"][2:]; r0 = int(d[0:64], 16); r1 = int(d[64:128], 16)
            rt, rb = (r0, r1) if p["es0"] else (r1, r0)
            if rt <= 0 or rb <= 0: continue
            n_sync += 1; pr = rb / rt; liq = rb / 1e18
            p["lmax"] = max(p.get("lmax", 0.0), liq); p["liq"] = liq
            if "t0" not in p: p["t0"] = ahora; p["p0"] = pr
            elif ahora - p["t0"] <= 60:
                if rt < p["rt"]: p["nb"] += 1; p.setdefault("bh", []).append((x.get("transactionHash"), p["rt"] - rt))
                elif rt > p["rt"]: p["ns"] += 1; p.setdefault("sh", []).append((x.get("transactionHash"), rt - p["rt"]))
            p["rt"] = rt; p["ult"] = pr
            if ahora - p["t0"] > 60 and p.get("pend"):      # entrada en el swap siguiente a la decisión
                pos[par] = dict(pe=pr, te=ahora, abierta=True, liq_e=liq, liq_ult=liq); p["pend"] = False
                try: cotizar_compra(par, pos[par], p["tok"])
                except Exception as e: pos[par]["cdet"] = "error:" + str(e)[:40]
                for f in filas:
                    if f["par"] == par and f["estado"] == "decidida":
                        f.update(estado="abierta", p_entrada=pr, liq_bnb=round(liq, 3),
                                 sombra_filtro="si" if int(f["ventas_60s"]) >= 1 and liq < 30 else "no")
                        if f.get("filtro_rug") == "pasa":   # filtro anti-rug: liquidez otra vez justo al entrar
                            m2, d2 = FR.evaluar([], CONTEO, "bsc", liq_max=p.get("lmax"), liq_ahora=liq, aportado=p.get("lmax"), retirado=p.get("ret"))
                            if m2 == "retiro_liquidez": f.update(filtro_rug=m2, filtro_det="al entrar: " + d2)
                continue
            if par in pos and pos[par].get("abierta"):
                q = pos[par]; q["liq_ult"] = liq; r = pr / q["pe"]
                el = ahora - q["te"]; mi = str(int(el // 60))
                if int(mi) <= 15: q.setdefault("cam", {})[mi] = round(r, 3)      # último precio visto en cada minuto
                if "s6" not in q and el >= 360:
                    q["s6"] = (r, "t6")              # sombra: vende al 1.er swap tras 6 min
                    if q.get("ct") and "c6" not in q:
                        try: cotizar_venta(par, q)
                        except Exception as e: q["c6"] = ""; q["cdet"] = "error:" + str(e)[:40]
                if p.get("burn_t", 0) > q["te"] and liq < 0.2 * q["liq_e"]: cerrar(par, 0, "rug", ahora)
                elif r >= 2: cerrar(par, 2.0, "tp", ahora)
                elif r <= 0.5: cerrar(par, r, "piso", ahora)
                else: q["ultimo"] = r
        ult = b
    ahora = time.time()
    for par, p in list(pares.items()):
        if p.get("t0") and not p["dec"] and ahora - p["t0"] >= 60:
            p["dec"] = True
            if p["nb"] >= 5:
                ok, por = contrato_ok(p["tok"])
                if ok:
                    p["pend"] = True
                    fr_m, fr_d = filtro(par, p)
                    filas.append(dict(t_senal_utc=hhmm(ahora), contrato=p["tok"], par=par, compras_60s=p["nb"], ventas_60s=p["ns"],
                                      subida_60s=round(p["ult"] / p["p0"], 3), liq_bnb="", p_entrada="", estado="decidida",
                                      mult="", usd20="", t_salida_utc="", motivo="",
                                      dexscreener="https://dexscreener.com/bsc/" + par, sim_venta=sim_venta(p["tok"], par),
                                      filtro_rug=fr_m, filtro_det=fr_d))
                    print(hhmm(ahora), "SEÑAL", p["tok"], p["nb"], p["ns"], flush=True)
        if ahora - p["visto"] > 900 and not p.get("t0"): pares.pop(par, None)            # sin liquidez en 15 min
        elif p["dec"] and par not in pos and not p.get("pend"): pares.pop(par, None)
    for par, q in list(pos.items()):
        if q.get("abierta") and ahora - q["te"] > 86400: cerrar(par, q.get("ultimo", 1.0), "24h", ahora)
    time.sleep(max(0, 3 - (time.time() - t0)))

for f in filas:
    if f["estado"] == "abierta" and f["par"] in pos: f["camino_min"] = camino(pos[f["par"]])
json.dump({"pares": pares, "pos": pos, "ult": ult}, open(EST, "w"))
CONTEO.guardar()
with open(TSV, "w") as f:
    w = csv.DictWriter(f, COLS, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(filas)
cer = [f for f in filas if f["estado"] == "cerrada"]; u = [float(f["usd20"]) for f in cer]
g = sum(x for x in u if x > 0); pe = sum(x for x in u if x < 0)
txt = (f"actualizado {hhmm(time.time())} UTC | regla BSC minuto 1 honestos en papel (desde 24-dic)\n"
       f"señales {len(filas)} | abiertas {sum(f['estado'] in ('abierta','decidida') for f in filas)} | cerradas {len(cer)}"
       f" | ganan {sum(x > 0 for x in u)} | ganancias +{g:.2f} / pérdidas {pe:.2f} | neto {g + pe:+.2f} USD (20 por entrada, costo 12 %)\n"
       f"este turno: pares WBNB nuevos {n_new}, Sync de pares seguidos {n_sync}, errores RPC {n_err}, bloques saltados {saltados}, último bloque {ult}\n")
# 1-ene (lista 144 #4): la misma cifra con rugs, sin top3 y mitades por fecha en la misma línea de lectura.
_c = sorted(cer, key=lambda f: f.get("t_senal_utc", "")); _h = len(_c) // 2
txt += (f"  misma regla: rugs {sum(f.get('motivo') == 'rug' for f in cer)} (cuentan -20) | sin top3 {sum(sorted(u)[:-3]) if len(u) > 3 else 0:+.2f}"
        f" | mitad 1 {sum(float(f['usd20']) for f in _c[:_h]):+.2f} / mitad 2 {sum(float(f['usd20']) for f in _c[_h:]):+.2f}"
        f" | NO COBRABLE: real 31-dic 6/6 rugs; compras del minuto 1 = red del creador\n")
def linea(nom, xs):
    if not xs: return f"{nom}: 0 cerradas\n"
    gg = sum(x for x in xs if x > 0); pp = sum(x for x in xs if x < 0); s3 = sum(sorted(xs)[:-3]) if len(xs) > 3 else 0
    return f"{nom}: cerradas {len(xs)} | ganan {sum(x > 0 for x in xs)} | +{gg:.2f} / {pp:.2f} | neto {gg + pp:+.2f} | sin top3 {s3:+.2f}\n"
nuevas = [f for f in cer if f.get("sombra_filtro") in ("si", "no")]       # solo las abiertas desde que existe la sombra
txt += "SOMBRA (no cambia la regla; desde 24-dic ~21 UTC):\n"
txt += linea(" regla tal cual (mismas filas)", [float(f["usd20"]) for f in nuevas])
txt += linea(" filtro ventas>=1 y liq<30 BNB", [float(f["usd20"]) for f in nuevas if f.get("sombra_filtro") == "si"])
txt += linea(" salida a 6 min", [float(f["s6_usd20"]) for f in nuevas])
txt += linea(" filtro + salida a 6 min", [float(f["s6_usd20"]) for f in nuevas if f.get("sombra_filtro") == "si"])
cq = [f for f in nuevas if f.get("cot_det")]
cu = [float(f["cot_usd5"]) for f in cq if f.get("cot_usd5") not in ("", None)]
if cq:
    gg = sum(x for x in cu if x > 0); pp = sum(x for x in cu if x < 0)
    txt += (f"COTIZACIÓN PROPIA (papel, {COT_USD:.0f} USD, compra al entrar y venta a 6 min, sin firmar; desde 30-dic): con dato {len(cq)}"
            f" | cotizadas {len(cu)} | venta falla {sum(1 for f in cq if str(f['cot_det']).startswith('VENTA_FALLA'))}"
            f" | +{gg:.2f} / {pp:.2f} | neto {gg + pp:+.2f} USD\n")
fr_ = [f for f in nuevas if f.get("filtro_rug")]
if fr_:
    txt += "FILTRO ANTI-RUG (desde 1-ene; la regla solo entra si pasa; las rechazadas se siguen en sombra para medir lo evitado):\n"
    txt += linea(" pasa (regla con filtro)", [float(f["usd20"]) for f in fr_ if f["filtro_rug"] == "pasa"])
    txt += linea(" pasa + filtro ventas>=1 y liq<30 + salida 6 min", [float(f["s6_usd20"]) for f in fr_ if f["filtro_rug"] == "pasa" and f.get("sombra_filtro") == "si"])
    for m in sorted({f["filtro_rug"] for f in fr_} - {"pasa"}):
        xs = [f for f in fr_ if f["filtro_rug"] == m]
        txt += linea(f" rechazada {m} (rugs {sum(f['motivo'] == 'rug' for f in xs)})", [float(f["usd20"]) for f in xs])
open(RES, "w").write(txt); print(txt)
if n_new == 0: raise SystemExit("bsc_min1: 0 pares nuevos leídos")
