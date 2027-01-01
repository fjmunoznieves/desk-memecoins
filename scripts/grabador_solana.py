"""Grabador Solana al minuto (Fran OK 4-dic 17:23 UTC: "ok - estudio aparte, no cambia nada de lo que ya llevamos"). Paper, solo lectura.
Graba desde el NACIMIENTO cada token nuevo de pump.fun (PumpPortal, websocket público gratis, sin llave) y todas sus compras/ventas
durante sus primeras VENTANA_MIN minutos (por defecto 120). También graba migraciones. No toca nada del frente W ni de la escucha.
Salida: datos/estudios/solana_min/AAAA-MM-DD/HH_<turno>.jsonl.gz (una línea por evento, campos reducidos) + resumen del turno.
Variables: MINUTOS (duración del turno), VENTANA_MIN, TURNO (etiqueta)."""
import asyncio, json, time, os, gzip, collections, datetime as dt
MINUTOS = float(os.environ.get("MINUTOS", 340)); VENTANA = float(os.environ.get("VENTANA_MIN", 120)) * 60
# 1-ene-2027 (Fran OK 11:51 UTC "OK cambiar grabador Solana"): medido 30-dic, de 62 tokens que pasaron 100k solo 7 tenían trades de curva
# grabados (turnos de 1 h: solo se seguían los nacidos en el turno, 120 min). Ahora: (1) se ADOPTA cualquier token de pump.fun cuyo MC en
# la curva llegue a UMBRAL_SOL aunque haya nacido en otro turno; (2) un token se deja de seguir por INACTIVIDAD (sin trades INACTIVO_MIN),
# no por edad. Los trades de un token adoptado llevan "adop":1 en su primer evento.
UMBRAL_SOL = float(os.environ.get("UMBRAL_SOL", 45)); INACTIVO = float(os.environ.get("INACTIVO_MIN", 45)) * 60
TURNO = os.environ.get("TURNO", "x"); BASE = "datos/estudios/solana_min/"
CAMPOS = ("txType", "mint", "traderPublicKey", "solAmount", "tokenAmount", "marketCapSol", "vSolInBondingCurve", "vTokensInBondingCurve",
          "newTokenBalance", "pool", "name", "symbol", "initialBuy", "bondingCurveKey", "signature")
# 4-dic: la prueba de 15 min dio 112 create y 0 trades: PumpPortal acepta subscribeTokenTrade pero no manda trades gratis.
# Los trades salen de los logs del programa pump.fun (logsSubscribe en el RPC público, sin clave, sin Helius) con el mismo
# decodificador de la escucha (scripts/escucha_A.py, verificado 28-nov). Solo se guardan trades de tokens nacidos en el turno.
import base64, struct, hashlib
_src = open("scripts/escucha_A.py").read()
_ns = dict(base64=base64, struct=struct, hashlib=hashlib, time=time)
exec(_src[_src.index("PUMP = "):_src.index("class Conexion")], _ns)
decodificar, PUMP, PSWAP = _ns["decodificar"], _ns["PUMP"], _ns["PSWAP"]
# 16-dic (Fran OK 13:12 UTC): papel compradores EN VIVO cada 5 min dentro del grabador (regla congelada, solo registra). Ver scripts/papel_vivo.py
import papel_vivo as PV
# 1-ene-2027 (pedido de Fran 28-nov / 23-dic / 31-dic): reevaluador de TODOS los tokens seguidos cada 60 s hasta descartarlos. Ver scripts/reeval_solana.py
import reeval_solana as RV
PV.GANCHO = RV.gancho_historia
def rv_agregar(e):
    try: RV.agregar(e)
    except Exception as ex: n["reeval_agregar_error " + type(ex).__name__] += 1
# 4-dic prueba2: mainnet-beta cortó 14 veces en 15 min -> dos servidores a la vez, sin duplicar (por firma)
RPCS = [u for u in os.environ.get("GRAB_WS", "wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com").split(",") if u]
VISTAS = collections.OrderedDict()
n = collections.Counter(); vivos = {}; t0 = time.time(); f = None; hora_f = None
# 6-dic 13:46 UTC (Fran OK "1 y 2 procede"): seguir también los trades de PumpSwap de cada token MIGRADO durante SEGUIR_PS horas
# (para medir al cruce de 0,1M/0,15M quién compra/vende, creador, concentración). Pool del token: se detecta "Instruction: CreatePool"
# en los logs de PumpSwap y se lee la transacción (dueño de la cuenta del token base con mayor saldo = pool). Los pools se comparten entre
# turnos en la rama datos-solana-min (pools/<turno>.json, API de GitHub cada 10 min) para no perder el seguimiento entre turnos.
SEGUIR_PS = float(os.environ.get("SEGUIR_PS_H", 6)) * 3600
POOLS = {}   # pool -> (mint, t_creado)
import urllib.request, base64 as _b64
REPO = os.environ.get("GITHUB_REPOSITORY", ""); GTOKEN = os.environ.get("GITHUB_TOKEN", "")
def _api(metodo, ruta, cuerpo=None):
    q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{ruta}", data=json.dumps(cuerpo).encode() if cuerpo else None, method=metodo,
                               headers={"Authorization": f"Bearer {GTOKEN}", "Accept": "application/vnd.github+json", "User-Agent": "desk-grabador"})
    return json.load(urllib.request.urlopen(q, timeout=30))
def pools_previos():
    if not (REPO and GTOKEN): return
    try:
        for it in _api("GET", "contents/pools?ref=datos-solana-min"):
            try:
                d = json.loads(_b64.b64decode(_api("GET", f"contents/pools/{it['name']}?ref=datos-solana-min")["content"]))
                for pool, (mint, tc) in d.items():
                    if time.time() - tc < SEGUIR_PS: POOLS.setdefault(pool, (mint, tc))
            except Exception as e: n["pools_previos_error"] += 1
        n["pools_previos"] = len(POOLS)
    except Exception as e: n["pools_previos_error " + type(e).__name__] += 1
def pools_subir():
    if not (REPO and GTOKEN): return
    ruta = f"contents/pools/{TURNO}.json"; propios = {k: v for k, v in POOLS.items() if v[1] >= t0 - 60}
    cuerpo = {"message": f"pools PumpSwap turno {TURNO}", "branch": "datos-solana-min", "content": _b64.b64encode(json.dumps(propios).encode()).decode()}
    try:
        try: cuerpo["sha"] = _api("GET", f"{ruta}?ref=datos-solana-min")["sha"]
        except Exception: pass
        _api("PUT", ruta, cuerpo); n["pools_subidos"] += 1
    except Exception as e: n["pools_subir_error " + type(e).__name__] += 1
RPC_HTTP = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
def pool_de_tx(sig):
    for i in range(6):
        try:
            q = urllib.request.Request(RPC_HTTP[i % 2], data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getTransaction", "params": [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0, "commitment": "confirmed"}]}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-grabador"})
            r = json.load(urllib.request.urlopen(q, timeout=20)).get("result")
            if r:
                bal = [b for b in (r.get("meta", {}).get("postTokenBalances") or []) if b.get("mint", "").endswith("pump") and b.get("owner")]
                if not bal: return None
                b = max(bal, key=lambda b: float((b.get("uiTokenAmount") or {}).get("uiAmount") or 0))
                return b["mint"], b["owner"]
        except Exception: pass
        time.sleep(3 + 2 * i)
    return None
def archivo():
    global f, hora_f
    h = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d/%H")
    if h != hora_f:
        if f: f.close()
        d, hh = h.split("/"); os.makedirs(BASE + d, exist_ok=True)
        f = gzip.open(f"{BASE}{d}/{hh}_{TURNO}.jsonl.gz", "at"); hora_f = h
    return f
async def sesion():
    import websockets
    async with websockets.connect("wss://pumpportal.fun/api/data", open_timeout=20, max_size=2**22, ping_interval=20) as ws:
        await ws.send(json.dumps({"method": "subscribeNewToken"})); await ws.send(json.dumps({"method": "subscribeMigration"}))
        ult_limpieza = time.time()
        while time.time() - t0 < MINUTOS * 60:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except asyncio.TimeoutError: n["silencio_60s"] += 1; continue
            tipo = m.get("txType")
            if not tipo: n["mensaje"] += 1; continue
            n[tipo] += 1; ahora = time.time()
            e = {k: m[k] for k in CAMPOS if k in m}; e["t"] = round(ahora, 2)
            archivo().write(json.dumps(e, separators=(",", ":")) + "\n")
            if tipo in ("create", "migrate"): PV.agregar(e); rv_agregar(e)
            if tipo == "create" and m.get("mint"):
                vivos[m["mint"]] = ahora
            elif tipo in ("buy", "sell"): n["trades"] += 1
            if ahora - ult_limpieza > 60:   # dejar de seguir los que pasaron su ventana
                viejos = [k for k, t in vivos.items() if ahora - t > INACTIVO]
                for k in viejos: vivos.pop(k)
                ult_limpieza = ahora; n["max_seguidos"] = max(n["max_seguidos"], len(vivos))
async def logs(RPC):
    import websockets
    async with websockets.connect(RPC, open_timeout=20, max_size=2**24, ping_interval=20) as ws:
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe", "params": [{"mentions": [PUMP]}, {"commitment": "confirmed"}]}))
        while time.time() - t0 < MINUTOS * 60:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except asyncio.TimeoutError: n["logs_silencio_60s"] += 1; continue
            v = (((m.get("params") or {}).get("result") or {}).get("value") or {})
            if not v or v.get("err"): continue
            sig = v.get("signature"); n["logs_tx_" + RPC.split("//")[1].split(".")[0]] += 1
            if sig in VISTAS: continue
            VISTAS[sig] = 1
            if len(VISTAS) > 200000: VISTAS.popitem(last=False)
            n["logs_tx"] += 1
            for e in decodificar(v.get("logs")):
                if e["dex"] != "pf": continue
                n["logs_trades_pf"] += 1
                adop = 0
                if e["clave"] not in vivos and (e["precio"] or 0) * 1e9 >= UMBRAL_SOL:
                    adop = 1; n["adoptados"] += 1
                if e["clave"] in vivos or adop:
                    vivos[e["clave"]] = time.time()   # última actividad
                    n["trades"] += 1
                    ev = dict(txType="buy" if e["compra"] else "sell", mint=e["clave"], trader=e["usuario"], sol=round(e["sol"], 6),
                              precio=e["precio"], ts=e["ts"], t=round(time.time(), 2), sig=v.get("signature"))
                    if adop: ev["adop"] = 1
                    archivo().write(json.dumps(ev, separators=(",", ":")) + "\n"); PV.agregar(ev); rv_agregar(ev)
async def logs_ps(RPC):
    import websockets
    async with websockets.connect(RPC, open_timeout=20, max_size=2**24, ping_interval=20) as ws:
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe", "params": [{"mentions": [PSWAP]}, {"commitment": "confirmed"}]}))
        while time.time() - t0 < MINUTOS * 60:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except asyncio.TimeoutError: n["ps_silencio_60s"] += 1; continue
            v = (((m.get("params") or {}).get("result") or {}).get("value") or {})
            if not v or v.get("err"): continue
            sig = v.get("signature"); n["ps_tx_" + RPC.split("//")[1].split(".")[0]] += 1
            if ("ps", sig) in VISTAS: continue
            VISTAS[("ps", sig)] = 1
            if len(VISTAS) > 200000: VISTAS.popitem(last=False)
            lg = v.get("logs") or []
            if any("Instruction: CreatePool" in l for l in lg):
                n["ps_createpool"] += 1
                r = await asyncio.to_thread(pool_de_tx, sig)
                if r:
                    mint, pool = r; POOLS[pool] = (mint, time.time()); n["ps_pools_nuevos"] += 1
                    archivo().write(json.dumps(dict(txType="ps_pool", mint=mint, pool=pool, t=round(time.time(), 2), sig=sig), separators=(",", ":")) + "\n")
            for e in decodificar(lg):
                if e["dex"] != "ps" or e["clave"] not in POOLS: continue
                mint, tc = POOLS[e["clave"]]
                if time.time() - tc > SEGUIR_PS: continue
                n["ps_trades"] += 1
                ev = dict(txType="ps_buy" if e["compra"] else "ps_sell", mint=mint, pool=e["clave"], trader=e["usuario"], sol=round(e["sol"], 6),
                          precio=e["precio"], ts=e["ts"], t=round(time.time(), 2), sig=sig)
                archivo().write(json.dumps(ev, separators=(",", ":")) + "\n"); PV.agregar(ev); rv_agregar(ev)
async def papel_cada_5min():
    # espera 6 min para que el turno anterior haya subido sus archivos, carga historia y evalúa cada 5 min (errores no tumban el grabador)
    await asyncio.sleep(360)
    try: await asyncio.to_thread(PV.cargar_historia)
    except Exception as ex: n["papel_vivo_carga_error " + type(ex).__name__] += 1
    while time.time() - t0 < MINUTOS * 60 - 30:
        try:
            await asyncio.to_thread(PV.cargar_historia, False)   # archivos que el turno anterior subió después de la carga inicial
            nuevas = await asyncio.to_thread(PV.evaluar)
            if nuevas: await asyncio.to_thread(PV.subir, nuevas)
        except Exception as ex: n["papel_vivo_error " + type(ex).__name__] += 1
        await asyncio.sleep(PV.CADA)
async def reeval_cada_60s():
    # corre en el mismo hilo del grabador (sin carreras con los websockets); la subida a la rama va en otro hilo. Errores no tumban el grabador.
    while time.time() - t0 < MINUTOS * 60 - 30:
        await asyncio.sleep(RV.CADA)
        try:
            await asyncio.to_thread(RV.sol_usd)   # red fuera del hilo principal (cacheado 10 min)
            ini = time.time(); foto = RV.tick(); n["reeval_tick_max_s"] = max(n["reeval_tick_max_s"], round(time.time() - ini, 2))
            if foto: await asyncio.to_thread(RV.subir)
        except Exception as ex: n["reeval_error " + type(ex).__name__] += 1
async def pools_cada_10min():
    while time.time() - t0 < MINUTOS * 60 - 30:
        await asyncio.sleep(600); await asyncio.to_thread(pools_subir)
async def bucle(f_, etiqueta):
    # 6-dic: con la 2.ª conexión (PumpSwap) mainnet-beta responde 429 (InvalidStatus) y reintentar a 1 s lo empeoraba
    # (h16: 126 cortes). Ante 429 se espera 5, 10, 20, 40, 60 s; se vuelve a 1 s si la sesión duró > 60 s.
    k = 0
    while time.time() - t0 < MINUTOS * 60 - 30:
        ini = time.time()
        try: await f_()
        except Exception as ex:
            n["reconexiones_" + etiqueta] += 1; n["error " + etiqueta + " " + type(ex).__name__] += 1
            rc, sc = getattr(ex, "rcvd", None), getattr(ex, "sent", None)
            if isinstance(ex, Exception) and type(ex).__name__.startswith("ConnectionClosed"):
                n[f"cierre {etiqueta} rcvd={getattr(rc, 'code', None)} sent={getattr(sc, 'code', None)} {str(getattr(sc, 'reason', '') or getattr(rc, 'reason', ''))[:40]}"] += 1
            if time.time() - ini > 60: k = 0
            if type(ex).__name__ == "InvalidStatus": k += 1; await asyncio.sleep(min(60, 5 * 2 ** (k - 1)))
            else: await asyncio.sleep(0.2 if type(ex).__name__ == "ConnectionClosedError" else 1)
async def main():
    await asyncio.to_thread(pools_previos)
    await asyncio.gather(bucle(sesion, "pp"), *[bucle(lambda u=u: logs(u), "rpc" + str(i)) for i, u in enumerate(RPCS)],
                         *[bucle(lambda u=u: logs_ps(u), "ps" + str(i)) for i, u in enumerate(RPCS)], pools_cada_10min(), papel_cada_5min(), reeval_cada_60s())
asyncio.run(main())
if f: f.close()
try:   # 16-dic: última evaluación con todo lo grabado (cubre cruces de los últimos minutos del turno, antes que el turno siguiente tenga la historia)
    PV.cargar_historia(False); _nv = PV.evaluar(); PV.subir(_nv); PV.n["detecciones_cierre"] += len(_nv)
except Exception as ex: PV.n["error_cierre " + type(ex).__name__] += 1
try: RV.tick(); RV.subir()
except Exception as ex: n["reeval_cierre_error " + type(ex).__name__] += 1
pools_subir()
res = dict(turno=TURNO, inicio=dt.datetime.fromtimestamp(t0, dt.UTC).strftime("%Y-%m-%d %H:%M"), minutos=round((time.time() - t0) / 60, 1), **n)
res.update({"papel_vivo " + k: v for k, v in PV.n.items()})
res.update({"reeval " + k: v for k, v in RV.n.items()})
os.makedirs(BASE + "turnos", exist_ok=True)   # un archivo por turno (los turnos se solapan; sin choques al guardar)
json.dump(res, open(BASE + f"turnos/{dt.datetime.fromtimestamp(t0, dt.UTC):%Y-%m-%d_%H%M}_{TURNO}.json", "w"))
print(json.dumps(res))
# CONTROL: un turno sin trades o con pocos create es FALLA (se ve en el resumen)
if n["create"] < 10 * res["minutos"] / 60 or n["trades"] == 0: print("::warning::CONTROL grabador: pocos create o 0 trades")
