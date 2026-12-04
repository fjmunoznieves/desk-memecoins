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
        if vivos: await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": list(vivos)}))   # reconexión: volver a suscribir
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
                vivos[m["mint"]] = ahora; await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": [m["mint"]]}))
            elif tipo in ("buy", "sell"): n["trades"] += 1
            if ahora - ult_limpieza > 60:   # dejar de seguir los que pasaron su ventana
                viejos = [k for k, t in vivos.items() if ahora - t > VENTANA]
                if viejos: await ws.send(json.dumps({"method": "unsubscribeTokenTrade", "keys": viejos}))
                for k in viejos: vivos.pop(k)
                ult_limpieza = ahora; n["max_seguidos"] = max(n["max_seguidos"], len(vivos))
async def main():
    while time.time() - t0 < MINUTOS * 60 - 30:
        try: await sesion()
        except Exception as ex: n["reconexiones"] += 1; n["error " + type(ex).__name__] += 1; await asyncio.sleep(5)
asyncio.run(main())
if f: f.close()
res = dict(turno=TURNO, inicio=dt.datetime.fromtimestamp(t0, dt.UTC).strftime("%Y-%m-%d %H:%M"), minutos=round((time.time() - t0) / 60, 1), **n)
os.makedirs(BASE, exist_ok=True)
with open(BASE + "turnos.tsv", "a") as g: g.write(json.dumps(res) + "\n")
print(json.dumps(res))
# CONTROL: un turno sin trades o con pocos create es FALLA (se ve en el resumen)
if n["create"] < 10 * res["minutos"] / 60 or n["trades"] == 0: print("::warning::CONTROL grabador: pocos create o 0 trades")
