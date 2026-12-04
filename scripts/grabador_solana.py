"""Grabador Solana al minuto (Fran OK 4-dic 17:23 UTC: "ok - estudio aparte, no cambia nada de lo que ya llevamos"). Paper, solo lectura.
Graba desde el NACIMIENTO cada token nuevo de pump.fun (PumpPortal, websocket público gratis, sin llave) y todas sus compras/ventas
durante sus primeras VENTANA_MIN minutos (por defecto 120). También graba migraciones. No toca nada del frente W ni de la escucha.
Salida: datos/estudios/solana_min/AAAA-MM-DD/HH_<turno>.jsonl.gz (una línea por evento, campos reducidos) + resumen del turno.
Variables: MINUTOS (duración del turno), VENTANA_MIN, TURNO (etiqueta)."""
import asyncio, json, time, os, gzip, collections, datetime as dt
MINUTOS = float(os.environ.get("MINUTOS", 340)); VENTANA = float(os.environ.get("VENTANA_MIN", 120)) * 60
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
decodificar, PUMP = _ns["decodificar"], _ns["PUMP"]
# 4-dic prueba2: mainnet-beta cortó 14 veces en 15 min -> dos servidores a la vez, sin duplicar (por firma)
RPCS = [u for u in os.environ.get("GRAB_WS", "wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com").split(",") if u]
VISTAS = collections.OrderedDict()
n = collections.Counter(); vivos = {}; t0 = time.time(); f = None; hora_f = None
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
            if tipo == "create" and m.get("mint"):
                vivos[m["mint"]] = ahora
            elif tipo in ("buy", "sell"): n["trades"] += 1
            if ahora - ult_limpieza > 60:   # dejar de seguir los que pasaron su ventana
                viejos = [k for k, t in vivos.items() if ahora - t > VENTANA]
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
                if e["clave"] in vivos:
                    n["trades"] += 1
                    archivo().write(json.dumps(dict(txType="buy" if e["compra"] else "sell", mint=e["clave"], trader=e["usuario"], sol=round(e["sol"], 6),
                                                    precio=e["precio"], ts=e["ts"], t=round(time.time(), 2), sig=v.get("signature")), separators=(",", ":")) + "\n")
async def bucle(f_, etiqueta):
    while time.time() - t0 < MINUTOS * 60 - 30:
        try: await f_()
        except Exception as ex: n["reconexiones_" + etiqueta] += 1; n["error " + etiqueta + " " + type(ex).__name__] += 1; await asyncio.sleep(1)
async def main():
    await asyncio.gather(bucle(sesion, "pp"), *[bucle(lambda u=u: logs(u), "rpc" + str(i)) for i, u in enumerate(RPCS)])
asyncio.run(main())
if f: f.close()
res = dict(turno=TURNO, inicio=dt.datetime.fromtimestamp(t0, dt.UTC).strftime("%Y-%m-%d %H:%M"), minutos=round((time.time() - t0) / 60, 1), **n)
os.makedirs(BASE + "turnos", exist_ok=True)   # un archivo por turno (los turnos se solapan; sin choques al guardar)
json.dump(res, open(BASE + f"turnos/{dt.datetime.fromtimestamp(t0, dt.UTC):%Y-%m-%d_%H%M}_{TURNO}.json", "w"))
print(json.dumps(res))
# CONTROL: un turno sin trades o con pocos create es FALLA (se ve en el resumen)
if n["create"] < 10 * res["minutos"] / 60 or n["trades"] == 0: print("::warning::CONTROL grabador: pocos create o 0 trades")
