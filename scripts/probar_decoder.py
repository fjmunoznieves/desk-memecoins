"""29-nov (medición): ¿el decodificador de escucha_A.py saca trades del pool suscrito? Solo lectura, websocket público."""
import asyncio, json, os, sys, time, collections
sys.path.insert(0, "scripts")
import websockets
from escucha_A import decodificar
CLAVES = os.environ["CLAVES"].split(",")
WS = os.environ.get("WS", "wss://solana-rpc.publicnode.com")
DUR = int(os.environ.get("DUR", "90"))

async def uno(WS):
    c = collections.Counter(); ej = []
    async with websockets.connect(WS, max_size=None, ping_interval=20) as ws:
        for i, k in enumerate(CLAVES):
            await ws.send(json.dumps({"jsonrpc": "2.0", "id": i + 1, "method": "logsSubscribe", "params": [{"mentions": [k]}, {"commitment": "confirmed"}]}))
        sid = {}; fin = time.time() + DUR
        while time.time() < fin:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), fin - time.time()))
            except asyncio.TimeoutError: break
            if "id" in m:
                sid[m.get("result")] = CLAVES[m["id"] - 1]
                if "error" in m or not isinstance(m.get("result"), int): print("SUB", CLAVES[m["id"] - 1][:6], m)
                continue
            p = m.get("params", {}); k = sid.get(p.get("subscription"), "?"); v = p.get("result", {}).get("value", {})
            c[f"{k[:6]} notif"] += 1
            if v.get("err"): c[f"{k[:6]} err"] += 1; continue
            evs = decodificar(v.get("logs"))
            if not evs: c[f"{k[:6]} sin_eventos"] += 1
            for e in evs:
                igual = e["clave"] == k
                c[f"{k[:6]} ev {e['dex']} clave==sub:{igual}"] += 1
                if len(ej) < 12: ej.append((k[:6], e["dex"], e["clave"][:10], igual, f"{e['precio']:.3g}", round(e["sol"], 4)))
    print(WS.split("?")[0].split("/v2/")[0], dict(c)); [print(" ", x) for x in ej]   # 29-nov: sin la clave en el log

async def main():
    lista = [w for w in os.environ.get("WS_LISTA", "wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com").split(",")]
    r = await asyncio.gather(*(uno(w) for w in lista), return_exceptions=True)
    for w, x in zip(lista, r):
        if isinstance(x, Exception): print("FALLÓ", w.split("?")[0].split("/v2/")[0], type(x).__name__, str(x)[:150])   # 29-nov: los dos servidores a la vez

asyncio.run(main())
