"""28-nov (Fran OK, arreglo de medición): la escucha no ve Raydium. Prueba de 90 s: logs de Raydium CPMM, LaunchLab y AMM v4
para verificar el formato de los eventos antes de decodificarlos. Solo lectura, websocket/RPC público."""
import asyncio, json, time, base64, hashlib, collections, urllib.request, os
_BASE = {"cpmm": "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1R", "launchlab": "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj", "steady": "FA2wage4WKTwYgtPmkaxsegNYze7Anje4bYzZLHyMTkA", "moonboy_cpmm": "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1R"}
# 29-nov: PROGS también acepta direcciones sueltas (pool, mint o programa) para probar qué suscripción recibe avisos
PROG = {k: _BASE.get(k, k) for k in os.environ.get("PROGS", "cpmm,launchlab").split(",") if k in _BASE or len(k) > 30}
DISC = {hashlib.sha256(f"event:{n}".encode()).digest()[:8].hex(): n for n in ("SwapEvent", "TradeEvent", "LpChangeEvent", "PoolCreateEvent")}
async def main():
    import websockets
    out = {k: dict(n=0, data=collections.Counter(), largos=collections.Counter(), muestras=[], firmas=[]) for k in PROG}
    async with websockets.connect(os.environ.get("WS", "wss://solana-rpc.publicnode.com"), open_timeout=20, max_size=2**23) as ws:
        ids = {}
        for i, (k, p) in enumerate(PROG.items()):
            await ws.send(json.dumps({"jsonrpc": "2.0", "id": i + 1, "method": "logsSubscribe", "params": [{"mentions": [p]}, {"commitment": "confirmed"}]}))
        t = time.time(); subs = {}
        while time.time() - t < 150:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 150))
            except Exception as e: print("ws cortado:", repr(e), "tras", round(time.time() - t), "s, mensajes", {k: o["n"] for k, o in out.items()}); break
            if "id" in m:
                if "result" in m: subs[m["result"]] = list(PROG)[m["id"] - 1]
                else: print("suscripción rechazada:", m.get("error"))
                continue
            prm = m.get("params") or {}; k = subs.get(prm.get("subscription"))
            if not k: continue
            v = (prm.get("result") or {}).get("value") or {}
            if v.get("err"): continue
            o = out[k]; o["n"] += 1
            for l in v.get("logs") or []:
                if l.startswith("Program data: ") or l.startswith("Program log: ray_log: "):
                    raw = base64.b64decode(l.split(": ")[-1])
                    tag = DISC.get(raw[:8].hex(), raw[:8].hex()) if l.startswith("Program data") else f"ray_log[{raw[0]}]"
                    o["data"][tag] += 1; o["largos"][f"{tag}:{len(raw)}"] += 1
                    if len(o["muestras"]) < 6 and tag in ("SwapEvent", "TradeEvent") or (tag.startswith("ray_log") and len(o["muestras"]) < 6):
                        o["muestras"].append(dict(tag=tag, b64=l.split(": ")[-1], firma=v["signature"]))
            if len(o["firmas"]) < 3: o["firmas"].append(v["signature"])
            if len(o.setdefault("logs", [])) < 5: o["logs"].append(v.get("logs"))
    # transacciones completas de 2 muestras por programa, para cruzar con saldos
    txs = {}
    for k, o in out.items():
        for s in [m["firma"] for m in o["muestras"]][:2]:
            try:
                req = urllib.request.Request("https://api.mainnet-beta.solana.com", data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getTransaction",
                      "params": [s, {"maxSupportedTransactionVersion": 0, "encoding": "jsonParsed"}]}).encode(), headers={"content-type": "application/json"})
                r = json.load(urllib.request.urlopen(req, timeout=30)).get("result") or {}
                mt = r.get("meta") or {}
                txs[s] = dict(pre=mt.get("preTokenBalances"), post=mt.get("postTokenBalances"), preSol=mt.get("preBalances", [])[:3], postSol=mt.get("postBalances", [])[:3],
                              cuentas=[a.get("pubkey") for a in (r.get("transaction") or {}).get("message", {}).get("accountKeys", [])][:20])
            except Exception as e: txs[s] = str(e)
            time.sleep(1.5)
    for o in out.values(): o["data"] = dict(o["data"]); o["largos"] = dict(o["largos"])
    os.makedirs("datos/pruebas", exist_ok=True)
    json.dump(dict(prog=out, txs=txs), open(f"datos/pruebas/raydium_{os.environ.get('PROGS', 'todos').replace(',', '_')[:40]}_{'mb' if 'mainnet' in os.environ.get('WS', '') else 'pn'}.json", "w"), indent=1)
    print({k: (o["n"], o["data"]) for k, o in out.items()})
asyncio.run(main())
