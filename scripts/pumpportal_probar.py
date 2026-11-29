"""28-nov: prueba de PumpPortal (flujo público gratis, sin llave): tokens nuevos, migraciones y trades. Solo lectura."""
import asyncio, json, time, os, collections
async def main():
    import websockets
    os.makedirs("datos/pumpportal", exist_ok=True)
    n = collections.Counter(); muestras = []; mints = []
    async with websockets.connect("wss://pumpportal.fun/api/data", open_timeout=20, max_size=2**22) as ws:
        await ws.send(json.dumps({"method": "subscribeNewToken"}))
        await ws.send(json.dumps({"method": "subscribeMigration"}))
        t = time.time(); trades_on = False
        fijos = [x for x in os.environ.get("MINTS", "").split(",") if x]   # 29-nov: mints activos (PumpSwap o curva) para ver si llegan sus trades
        if fijos:
            await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": fijos})); print("suscritos", len(fijos))
        while time.time() - t < 120:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 30))
            except asyncio.TimeoutError: break
            tipo = m.get("txType") or ("mensaje" if "message" in m else "otro")
            n[tipo] += 1
            if m.get("mint") in fijos: n[f"trade_fijo {m.get('mint')[:6]} {m.get('pool', '')}"] += 1
            if len(muestras) < 15: muestras.append(m)
            if tipo == "create" and len(mints) < 20: mints.append(m.get("mint"))
            if not trades_on and len(mints) >= 10:
                await ws.send(json.dumps({"method": "subscribeTokenTrade", "keys": mints})); trades_on = True
    json.dump({"segundos": 120, "conteo": n, "muestras": muestras}, open("datos/pumpportal/prueba.json", "w"), indent=1)
    print(dict(n))
asyncio.run(main())
