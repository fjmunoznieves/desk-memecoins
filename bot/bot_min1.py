"""BOT BSC MINUTO 1 (30-dic, pedido de Fran: probar la regla con 50 USD en entradas de 5 USD para detectar fallas).
Misma regla que el estudio en papel (scripts/bsc_min1_papel.py, filtro 'sombra'):
  par nuevo PancakeSwap V2 contra WBNB -> en su 1.er minuto >=5 compras y >=1 venta -> contrato limpio (sin marcas de
  trampa, no actualizable, dueño renunciado) -> entra en el swap siguiente al minuto 1 si la liquidez es < 30 BNB ->
  sale a los 6 min, o antes si x2 (toma de ganancia), -50 % (piso) o la liquidez se retira (rug).
Antes de cada compra (real_bsc.Ejecutor.comprar): ida y vuelta >= 85 %, código sin trampa y venta simulada en la red.

MODOS (min1.ini):
  simulacion (por defecto): arma cada orden real con la dirección del bot y la prueba en la red (estimate_gas), pero
             NUNCA firma ni envía. No usa la llave.
  real: exige modo = real, confirmo_real = si y llave.env. Lo enciende Fran a mano en el servidor.
TOPES (min1.ini): monto_usd 5, max_abiertas 10 (=50 USD), freno_perdida_usd 50 (con -50 realizado deja de comprar
y sigue vendiendo lo abierto). Registro: operaciones_min1.tsv y estado_min1.json en /opt/bot-wr.
1-ene-2027 FILTRO ANTI-RUG (filtro_rug.py, tras 6/6 rugs reales el 31-dic): antes de comprar revisa quién compró en el minuto 1
(grupo del creador: billeteras en >=10 tokens o vía 0x37dc/0xcc856ec1), cuántos externos distintos hubo, si la liquidez bajó
>50 % o si el creador vendió >50 %. Si no pasa: estado saltada, columna filtro_rug con el motivo. Sin el módulo no compra nada."""
import configparser, csv, json, os, re, sys, time, urllib.request
DIR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, DIR)
cfg = configparser.ConfigParser(); cfg.read(os.path.join(DIR, "min1.ini"))
c = lambda k, d, f=str: f(cfg.get("bot", k, fallback=str(d)).strip() or d)
MODO = c("modo", "simulacion"); MONTO = c("monto_usd", 5, float); MAXA = c("max_abiertas", 10, int)
FRENO = c("freno_perdida_usd", 50, float); LIQ_MAX = c("liq_max_bnb", 30, float)
MAXOPS = c("max_operaciones", 0, int)            # 0 = sin tope; prueba real 30-dic (Fran): 12 operaciones de 10 USD
SEGUIR = c("seguir_con_utilidades", "no") == "si"   # Fran 30-dic: pasado el tope, sigue con entradas pagadas por la ganancia ya cobrada
PARAR_VENTA = c("parar_si_venta_falla", "si") == "si"   # Fran 30-dic: si una venta falla, no compra más y vende lo abierto
if MODO not in ("simulacion", "real"): sys.exit("modo debe ser simulacion o real")
import real_bsc
sys.path.insert(0, os.path.join(DIR, "..", "scripts"))
try: import bsc_cotiza   # simulación de compra/venta con impuestos reales (eth_simulateV1, sin llave)
except ImportError: bsc_cotiza = None
try: import filtro_rug as FR   # 1-ene: filtro anti-rug (sin él, no compra)
except ImportError: FR = None
DIR_BOT = "0x814421E32Df6A8eDC8deA9c23746c887cC7DF6b1"
if MODO == "real":   # triple seguro, igual que el bot W-R
    if c("confirmo_real", "no") != "si": sys.exit("modo real exige confirmo_real = si en min1.ini")
    f = os.path.join(DIR, "llave.env")
    if not os.path.exists(f): sys.exit("modo real exige llave.env")
    llave = [l.split("=", 1)[1].strip() for l in open(f) if l.startswith("LLAVE=")][0]
    EX = real_bsc.Ejecutor(llave, desliz=c("deslizamiento_max", 0.12, float), reserva_gas_bnb=c("reserva_gas_bnb", 0.005, float)); del llave
else:
    EX = real_bsc.Ejecutor(None, simular_desde=c("direccion_simulada", DIR_BOT), desliz=c("deslizamiento_max", 0.12, float))

FAB = "0xca143ce32fe78f1f7019d7d551a6402fc5350c73"
PCRE = "0x0d3648bd0f6ba80134a33ba9275ac585d9d315f0ad8355cddefde31afa28d0e9"
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
LOGS = [("https://rpc-bsc.48.club", 40), ("https://bsc.blockrazor.xyz", 20)]
CALL = ["https://bsc-dataseed.bnbchain.org", "https://bsc-dataseed1.binance.org"]
MARCAS = (b"Token is frozen", b"Blocked DEX", bytes.fromhex("6316503bfe"))
EST = os.path.join(DIR, "estado_min1.json"); TSV = os.path.join(DIR, "operaciones_min1.tsv")
COLS = ["t_senal", "token", "par", "modo", "compras_60s", "ventas_60s", "liq_bnb", "estado", "t_compra", "usd_in", "tx_compra",
        "t_salida", "motivo", "usd_out", "neto_usd", "tx_venta", "detalle", "dexscreener", "filtro_rug"]
hhmm = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t))
malos = {}


def log(*a): print(hhmm(time.time()), *a, flush=True)


def _post(u, m, p, to=20):
    q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                               headers={"Content-Type": "application/json", "User-Agent": "desk-bot"})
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
    for u, mx in sorted(LOGS, key=lambda x: malos.get(x[0], 0)):
        if b - a + 1 > mx: continue
        try:
            r = _post(u, "eth_getLogs", [dict(filt, fromBlock=hex(a), toBlock=hex(b))])
            if "result" in r: return r["result"]
            malos[u] = malos.get(u, 0) + 1
        except Exception: malos[u] = malos.get(u, 0) + 1
    return None


def contrato_ok(t):
    co = call("eth_getCode", [t, "latest"])
    if not co or len(co) <= 2: return False, "sin_codigo"
    m = re.match(r"0x363d3d373d3d3d363d73([0-9a-fA-F]{40})5af4", co)
    if m: co = call("eth_getCode", ["0x" + m.group(1), "latest"]) or "0x"
    if any(x in bytes.fromhex(co[2:]) for x in MARCAS): return False, "trampa"
    for slot in ("0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"):
        if int(call("eth_getStorageAt", [t, slot, "latest"]) or "0x0", 16): return False, "actualizable"
    o = call("eth_call", [{"to": t, "data": "0x8da5cb5b"}, "latest"])
    if isinstance(o, str) and len(o) >= 66 and int(o[-40:], 16) not in (0, 0xdead): return False, "dueno_activo"
    return True, "limpio"


CONTEO = FR.Conteo("bsc", ruta=os.path.join(DIR, "filtro_rug_conteo_bsc.json")) if FR else None
RPCF = FR.rpc_de(CALL) if FR else None


def filtro(p):
    """Filtro anti-rug con las compras/ventas del 1.er minuto (tx.from / tx.to), creador del par y liquidez."""
    if not FR: return "sin_dato", "falta filtro_rug.py"
    try:
        cre = FR.txs(RPCF, [p.get("ctx")]).get(p.get("ctx"), (None,))[0] if p.get("ctx") else None
        comp, ven = FR.compras_de(RPCF, [tuple(b) for b in p.get("bh", [])], [tuple(v) for v in p.get("sh", [])])
        if comp is None: return "sin_dato", "no se leyeron las transacciones del minuto 1"
        m, d = FR.evaluar(comp, CONTEO, "bsc", p["tok"], creador=cre, ventas=ven, liq_max=p.get("lmax"), liq_ahora=p.get("liq"),
                          aportado=p.get("lmax"), retirado=p.get("ret"))
        CONTEO.sumar(p["tok"], [c[0] for c in comp])
        try: CONTEO.guardar()
        except Exception: pass
        return m, d
    except Exception as ex: return "sin_dato", "error " + str(ex)[:60]
    finally: p["bh"] = []; p["sh"] = []


def cargar():
    e = json.load(open(EST)) if os.path.exists(EST) else {}
    e.setdefault("pares", {}); e.setdefault("pos", {}); e.setdefault("realizado", 0.0)
    return e


def guardar(e): json.dump(e, open(EST + ".tmp", "w")); os.replace(EST + ".tmp", EST)


def fila(**k):
    nueva = not os.path.exists(TSV)
    with open(TSV, "a", newline="") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t", extrasaction="ignore")
        if nueva: w.writeheader()
        w.writerow(k)


def comprar(e, par, p, liq, ahora):
    abiertas = [q for q in e["pos"].values()]
    base = dict(t_senal=p["t_senal"], token=p["tok"], par=par, modo=MODO, compras_60s=p["nb"], ventas_60s=p["ns"],
                liq_bnb=round(liq, 3), dexscreener="https://dexscreener.com/bsc/" + par)
    if liq >= LIQ_MAX: return fila(**base, estado="saltada", detalle=f"liquidez {liq:.1f} >= {LIQ_MAX} BNB")
    fm, fd = p.get("fr") or ("sin_dato", "sin evaluar")
    if fm == "pasa" and FR:   # liquidez otra vez justo antes de comprar
        fm2, fd2 = FR.evaluar([], CONTEO, "bsc", liq_max=p.get("lmax"), liq_ahora=liq, aportado=p.get("lmax"), retirado=p.get("ret"))
        if fm2 == "retiro_liquidez": fm, fd = fm2, "al entrar: " + fd2
    if fm != "pasa":
        log("FILTRO RUG", p["tok"], fm, fd)
        return fila(**base, estado="saltada", detalle=f"filtro_rug: {fm} ({fd})", filtro_rug=fm)
    base["filtro_rug"] = "pasa"
    if len(abiertas) >= MAXA: return fila(**base, estado="saltada", detalle=f"tope {MAXA} abiertas")
    if e.get("parado"): return fila(**base, estado="saltada", detalle="parado: " + e["parado"])
    extra = False
    if MAXOPS and e.get("n_ops", 0) >= MAXOPS:
        libre = e["realizado"] - MONTO * sum(1 for q in abiertas if q.get("extra"))   # ganancia cobrada que no está ya en juego
        if not (SEGUIR and libre >= MONTO):
            return fila(**base, estado="saltada", detalle=f"tope de {MAXOPS} operaciones" + (f"; ganancia libre {libre:.2f} < {MONTO}" if SEGUIR else ""))
        extra = True
    if e["realizado"] <= -FRENO: return fila(**base, estado="saltada", detalle=f"freno: pérdida realizada {e['realizado']:.2f}")
    try: r = EX.comprar(par, p["tok"], MONTO, ida_vuelta_min=c("ida_vuelta_min", 0.85, float))
    except Exception as ex: r = {"error": "excepción " + str(ex)[:100]}
    if r.get("error"):
        log("NO COMPRA", p["tok"], r["error"]); return fila(**base, estado="no_compra", detalle=r["error"])
    e["n_ops"] = e.get("n_ops", 0) + 1; guardar(e)
    tok_n = r.get("tokens")
    if MODO != "real" and bsc_cotiza:   # tokens que de verdad llegarían (con impuesto de compra), no la cotización del router
        try: tok_n, err = bsc_cotiza.cot_compra(p["tok"], int(r["bnb"] * 1e18))
        except Exception as ex: tok_n, err = None, str(ex)[:60]
        if not tok_n: tok_n = r.get("esperado"); r["det"] = "tokens sin impuesto: " + str(err)
    e["pos"][par] = dict(tok=p["tok"], te=ahora, pe=p["ult"], liq_e=liq, liq_ult=liq, tokens=tok_n, ruta=r.get("ruta"),
                         usd_in=MONTO, tx=r.get("tx", "simulada"), base=base, extra=extra)
    log("COMPRA", MODO, p["tok"], r.get("tx", "simulada"))


def vender(e, par, motivo, ahora):
    q = e["pos"].pop(par); det = ""
    if MODO == "real":
        try: r = EX.vender(par, q["tok"], 1.0)
        except Exception as ex: r = {"error": "excepción " + str(ex)[:100]}
        if r.get("error"):   # no se pudo vender: queda abierta y se reintenta al siguiente swap
            q["fallos"] = q.get("fallos", 0) + 1; e["pos"][par] = q; log("VENTA FALLA", q["tok"], r["error"])
            if PARAR_VENTA and not e.get("parado"):
                e["parado"] = f"venta falló en {q['tok']} ({r['error'][:60]})"; guardar(e)
                log("PARADO: no compra más; sigue intentando vender lo abierto")
                fila(**q["base"], estado="venta_falla", t_compra=hhmm(q["te"]), usd_in=q["usd_in"], tx_compra=q["tx"], t_salida=hhmm(ahora), motivo=motivo, detalle=r["error"][:120])
            return
        out = r["usd"]; tx = r["tx"]
    else:   # simulación: venta real simulada (aprobación + venta con impuesto, saldo puesto en la billetera ficticia)
        try:
            if not bsc_cotiza: raise RuntimeError("falta bsc_cotiza.py")
            w, err = bsc_cotiza.cot_venta(q["tok"], int(q["tokens"]))
            if w is None: out = 0.0; det = err
            else: out = w / 1e18 * EX.bnb_usd()
        except Exception as ex: out = 0.0; det = "sin cotización de venta: " + str(ex)[:60]
        tx = "simulada"
    neto = out - q["usd_in"]; e["realizado"] += neto
    fila(**q["base"], estado="cerrada", t_compra=hhmm(q["te"]), usd_in=q["usd_in"], tx_compra=q["tx"], t_salida=hhmm(ahora),
         motivo=motivo, usd_out=round(out, 3), neto_usd=round(neto, 3), tx_venta=tx, detalle=det)
    log("VENTA", MODO, q["tok"], motivo, f"{neto:+.2f}", f"realizado {e['realizado']:+.2f}")


def main():
    if FR: FR.asegurar_columna(TSV, "filtro_rug")
    e = cargar(); pares, pos = e["pares"], e["pos"]
    log(f"bot minuto 1 iniciado en modo {MODO} | {MONTO} USD por entrada | máx {MAXA} abiertas | freno {FRENO} USD | tope {MAXOPS or 'sin'} operaciones (llevadas {e.get('n_ops', 0)}) | sigue con utilidades: {SEGUIR} | parar si venta falla: {PARAR_VENTA} | dirección {EX.yo}")
    ult = int(call("eth_blockNumber", []), 16) - 5; n = 0
    while True:
        try:
            lat = int(call("eth_blockNumber", []) or hex(ult), 16)
            if lat - ult > 200: ult = lat - 20
            if lat <= ult: time.sleep(1.5); continue
            a, b = ult + 1, min(lat, ult + 20)
            L1 = logs(a, b, {"address": FAB, "topics": [PCRE]}); L2 = logs(a, b, {"topics": [[SYNC, BURN]]})
            if L1 is None or L2 is None: time.sleep(2); continue
            ahora = time.time()
            for x in L1:
                t0_ = "0x" + x["topics"][1][-40:]; t1_ = "0x" + x["topics"][2][-40:]; par = ("0x" + x["data"][26:66]).lower()
                if WBNB not in (t0_.lower(), t1_.lower()): continue
                tok = t1_ if t0_.lower() == WBNB else t0_
                pares[par] = dict(tok=tok, es0=(tok.lower() == t0_.lower()), visto=ahora, nb=0, ns=0, dec=False,
                                  ctx=x.get("transactionHash"), bh=[], sh=[], lmax=0.0, ret=0.0)
            for x in L2:
                par = x["address"].lower(); p = pares.get(par)
                if not p: continue
                if x["topics"][0] == BURN:
                    p["burn_t"] = ahora
                    try: _d = x["data"][2:]; p["ret"] = p.get("ret", 0.0) + int(_d[64:128] if p["es0"] else _d[0:64], 16) / 1e18
                    except Exception: pass
                    continue
                d = x["data"][2:]; r0 = int(d[0:64], 16); r1 = int(d[64:128], 16)
                rt, rb = (r0, r1) if p["es0"] else (r1, r0)
                if rt <= 0 or rb <= 0: continue
                pr = rb / rt; liq = rb / 1e18
                p["lmax"] = max(p.get("lmax", 0.0), liq); p["liq"] = liq
                if "t0" not in p: p["t0"] = ahora; p["p0"] = pr
                elif ahora - p["t0"] <= 60:
                    if rt < p["rt"]: p["nb"] += 1; p.setdefault("bh", []).append((x.get("transactionHash"), p["rt"] - rt))
                    elif rt > p["rt"]: p["ns"] += 1; p.setdefault("sh", []).append((x.get("transactionHash"), rt - p["rt"]))
                p["rt"] = rt; p["ult"] = pr
                if ahora - p["t0"] > 60 and p.get("pend"):
                    p["pend"] = False; comprar(e, par, p, liq, ahora); continue
                if par in pos:
                    q = pos[par]; q["liq_ult"] = liq; r = pr / q["pe"]
                    if p.get("burn_t", 0) > q["te"] and liq < 0.2 * q["liq_e"]: vender(e, par, "rug", ahora)
                    elif r >= 2: vender(e, par, "tp", ahora)
                    elif r <= 0.5: vender(e, par, "piso", ahora)
                    elif ahora - q["te"] >= 360: vender(e, par, "t6", ahora)
            ult = b
            for par, p in list(pares.items()):
                if p.get("t0") and not p["dec"] and ahora - p["t0"] >= 60:
                    p["dec"] = True
                    if p["nb"] >= 5 and p["ns"] >= 1:
                        ok, por = contrato_ok(p["tok"])
                        if ok:
                            p["pend"] = True; p["t_senal"] = hhmm(ahora); p["fr"] = filtro(p)
                            log("SEÑAL", p["tok"], p["nb"], p["ns"], "filtro_rug", *p["fr"])
                if ahora - p["visto"] > 900 and not p.get("t0"): pares.pop(par, None)
                elif p["dec"] and par not in pos and not p.get("pend"): pares.pop(par, None)
            for par, q in list(pos.items()):   # sin swaps: igual se cierra a los 6 min (+1 min de margen)
                if ahora - q["te"] >= 420: vender(e, par, "t6_sin_swap", ahora)
            n += 1
            if n % 20 == 0: guardar(e)
            fin = e.get("parado") or (MAXOPS and e.get("n_ops", 0) >= MAXOPS and not (SEGUIR and e["realizado"] >= MONTO))
            if fin and not pos and not e.get("avisado_fin"):
                e["avisado_fin"] = True; guardar(e)
                log(f"PRUEBA TERMINADA: {e.get('n_ops', 0)} operaciones, realizado {e['realizado']:+.2f} USD" + (f" | {e['parado']}" if e.get("parado") else "") + " | ya no compra más")
        except Exception as ex:
            log("error ciclo", str(ex)[:160]); time.sleep(5)


if __name__ == "__main__":
    main()
