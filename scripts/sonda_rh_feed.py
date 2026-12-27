"""Sonda (solo lectura, papel): feed del secuenciador de Robinhood Chain vs nuestro sondeo RPC.
Se conecta 5 min a wss://feed.mainnet.chain.robinhood.com (sin llaves) y, a la vez, pregunta eth_blockNumber cada 0,1 s al RPC público.
Mide: mensajes/s del feed, bloques/s del RPC, y demora (llegada - timestamp del bloque, timestamp en segundos -> se compara la mediana de ambos)."""
import asyncio, json, time, statistics, urllib.request, os
import websockets
FEED = "wss://feed.mainnet.chain.robinhood.com"; RPC = "https://rpc.mainnet.chain.robinhood.com"; DUR = int(os.environ.get("SEG", "300"))
F = []; R = []; ERR = []
def rpc(m, p):
    q = urllib.request.Request(RPC, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
    return json.loads(urllib.request.urlopen(q, timeout=5).read())["result"]
async def feed():
    t_fin = time.time() + DUR
    try:
        async with websockets.connect(FEED, max_size=2**25, additional_headers={"Arbitrum-Feed-Client-Version": "2", "User-Agent": "desk-estudio"}) as ws:
            while time.time() < t_fin:
                try: raw = await asyncio.wait_for(ws.recv(), timeout=5)
                except asyncio.TimeoutError: continue
                ta = time.time(); d = json.loads(raw)
                for m in d.get("messages") or []:
                    h = (m.get("message") or {}).get("message", {}).get("header", {})
                    F.append((ta, m.get("sequenceNumber"), h.get("timestamp"), len((m.get("message") or {}).get("message", {}).get("l2Msg") or "")))
    except Exception as e: ERR.append("feed " + repr(e)[:200])
async def poll():
    t_fin = time.time() + DUR; ult = None; loop = asyncio.get_running_loop()
    while time.time() < t_fin:
        try:
            b = int(await loop.run_in_executor(None, rpc, "eth_blockNumber", []), 16); ta = time.time()
            if ult is not None and b > ult:
                blk = await loop.run_in_executor(None, rpc, "eth_getBlockByNumber", [hex(b), False])
                R.append((ta, b, int(blk["timestamp"], 16), len(blk["transactions"])))
            ult = b
        except Exception as e: ERR.append("rpc " + repr(e)[:120])
        await asyncio.sleep(0.1)
async def main(): await asyncio.gather(feed(), poll())
asyncio.run(main())
L = []
def p(s): L.append(s); print(s)
p(f"Sonda feed RH {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | {DUR} s")
if F:
    dl = [ta - ts for ta, sq, ts, n in F if ts]
    p(f"FEED: {len(F)} mensajes ({len(F)/DUR:.1f}/s) | seq {F[0][1]}..{F[-1][1]} | llegada - timestamp bloque: mediana {statistics.median(dl):.3f} s, p90 {sorted(dl)[int(.9*len(dl))]:.3f} s")
else: p("FEED: 0 mensajes")
if R:
    dl = [ta - ts for ta, b, ts, n in R]
    p(f"RPC sondeo 0,1 s: {len(R)} bloques nuevos vistos ({len(R)/DUR:.1f}/s) | llegada - timestamp: mediana {statistics.median(dl):.3f} s, p90 {sorted(dl)[int(.9*len(dl))]:.3f} s | tx/bloque mediana {statistics.median([n for *_, n in R])}")
p(f"errores: {len(ERR)} " + " | ".join(sorted(set(ERR))[:5]))
os.makedirs("datos/estudios/fran23", exist_ok=True)
open("datos/estudios/fran23/sonda_rh_feed_resumen.txt", "w").write("\n".join(L) + "\n")
