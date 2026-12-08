"""Grabador Meteora DBC + Raydium LaunchLab (Fran OK 7-dic 18:47 UTC, opción A: "grabador en vivo, gratis"). Paper, solo lectura, estudio aparte.
Escucha por logsSubscribe (RPC público, sin clave, sin Helius) los programas de lanzamiento de Meteora DBC (bags.fm, believe, etc.)
y Raydium LaunchLab (letsbonk), y guarda:
  - conteo de instrucciones por programa (para conocer los nombres reales de create/swap/migrate en los logs),
  - cada transacción de NACIMIENTO (Initialize*) y de GRADUACIÓN (Migrat*), con el mint resuelto por getTransaction.
Los trades de la curva no se decodifican en esta versión (solo se cuentan). Las velas post-graduación se bajan después de GeckoTerminal
igual que en mig180. Salida: datos/estudios/plat_min/AAAA-MM-DD/HH_<turno>.jsonl.gz + turnos/<...>.json (rama datos-solana-min)."""
import asyncio, json, time, os, gzip, collections, datetime as dt, urllib.request, re
MINUTOS = float(os.environ.get("MINUTOS", 60)); TURNO = os.environ.get("TURNO", "x"); BASE = "datos/estudios/plat_min/"
PROG = {"meteora_dbc": "dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN", "raydium_launchlab": "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj"}
RPCS = [u for u in os.environ.get("GRAB_WS", "wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com").split(",") if u]
RPC_HTTP = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
NO_MINT = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wDGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCecDdt9TQ8"}
n = collections.Counter(); INS = {k: collections.Counter() for k in PROG}; VISTAS = collections.OrderedDict(); t0 = time.time(); f = None; hora_f = None
def archivo():
    global f, hora_f
    h = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d/%H")
    if h != hora_f:
        if f: f.close()
        d, hh = h.split("/"); os.makedirs(BASE + d, exist_ok=True)
        f = gzip.open(f"{BASE}{d}/{hh}_{TURNO}.jsonl.gz", "at"); hora_f = h
    return f
def mints_de_tx(sig):
    for i in range(6):
        try:
            q = urllib.request.Request(RPC_HTTP[i % 2], data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getTransaction", "params": [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}]}).encode(),
                                       headers={"Content-Type": "application/json", "User-Agent": "desk-grabador"})
            r = json.load(urllib.request.urlopen(q, timeout=20)).get("result")
            if r:
                ms = sorted({b.get("mint") for b in (r.get("meta", {}).get("postTokenBalances") or []) if b.get("mint") and b.get("mint") not in NO_MINT})
                pre = sorted({b.get("mint") for b in (r.get("meta", {}).get("preTokenBalances") or []) if b.get("mint") and b.get("mint") not in NO_MINT})
                return ms, r.get("blockTime"), pre
        except Exception: pass
        time.sleep(3 + 2 * i)
    return None, None, None
async def logs(RPC, plat):
    import websockets
    async with websockets.connect(RPC, open_timeout=20, max_size=2**24, ping_interval=20) as ws:
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe", "params": [{"mentions": [PROG[plat]]}, {"commitment": "confirmed"}]}))
        while time.time() - t0 < MINUTOS * 60:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            except asyncio.TimeoutError: n[plat + "_silencio_60s"] += 1; continue
            v = (((m.get("params") or {}).get("result") or {}).get("value") or {})
            if not v or v.get("err"): continue
            sig = v.get("signature")
            if (plat, sig) in VISTAS: continue
            VISTAS[(plat, sig)] = 1
            if len(VISTAS) > 200000: VISTAS.popitem(last=False)
            n[plat + "_tx"] += 1; lg = v.get("logs") or []
            # instrucciones del programa: la línea "Program <PROG> invoke" va seguida de "Program log: Instruction: X"
            nombres = []
            for i, l in enumerate(lg):
                if l.startswith(f"Program {PROG[plat]} invoke") and i + 1 < len(lg):
                    mm = re.match(r"Program log: Instruction: (\w+)", lg[i + 1])
                    if mm: nombres.append(mm.group(1))
            for x in nombres: INS[plat][x] += 1
            tipo = "migra" if any("igrat" in x for x in nombres) else ("nace" if any(x.lower().startswith("initialize") and "config" not in x.lower() for x in nombres) else None)
            if tipo:
                n[f"{plat}_{tipo}"] += 1
                ms, bt, pre = await asyncio.to_thread(mints_de_tx, sig)
                archivo().write(json.dumps(dict(plat=plat, tipo=tipo, ins=nombres, mints=ms, pre=pre, bt=bt, t=round(time.time(), 2), sig=sig), separators=(",", ":")) + "\n")
async def bucle(f_, etiqueta):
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
    await asyncio.gather(*[bucle(lambda u=u, p=p: logs(u, p), f"{p}{i}") for p in PROG for i, u in enumerate(RPCS)])
asyncio.run(main())
if f: f.close()
res = dict(turno=TURNO, inicio=dt.datetime.fromtimestamp(t0, dt.UTC).strftime("%Y-%m-%d %H:%M"), minutos=round((time.time() - t0) / 60, 1), **n,
           instrucciones={k: dict(v.most_common(25)) for k, v in INS.items()})
os.makedirs(BASE + "turnos", exist_ok=True)
json.dump(res, open(BASE + f"turnos/{dt.datetime.fromtimestamp(t0, dt.UTC):%Y-%m-%d_%H%M}_{TURNO}.json", "w"))
print(json.dumps(res, indent=1))
for p in PROG:
    if n[p + "_tx"] == 0: print(f"::warning::CONTROL grabador plataformas: 0 tx de {p}")
