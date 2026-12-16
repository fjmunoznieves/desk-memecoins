"""Escucha A en segundos (21-nov, Fran OK "Sí, activar en papel"). SOLO LECTURA, paper.

Fuente gratis: websocket público de Solana (logsSubscribe), sin clave, no gasta Helius.
- Se suscribe a las billeteras A (datos/watchlist_A_oper.tsv).
- Decodifica de los logs los eventos de pump.fun (TradeEvent) y PumpSwap (BuyEvent/SellEvent):
  token/pool, si es compra o venta, precio en SOL, hora del bloque.
- Cuando una A compra, sigue ese token/pool ~90 min (todas las operaciones, máx 1 cada 2 s)
  para tener el precio a +10 s, +30 s, +60 s... y medir en papel copiar con distintas salidas.
Salida: datos/escucha/ev_AAAAMMDD.tsv (lo analiza scripts/escucha_an.py). No opera, no firma nada.
"""
import urllib.request
import asyncio, base64, csv, json, os, struct, subprocess, sys, time, datetime as dt

import websockets

# 25-nov (Fran OK "1 y 2 gratis"): varios servidores gratuitos sin clave; las conexiones se reparten entre ellos y,
# si una se cae, la siguiente reconexión prueba el otro servidor. Uso por servidor en ESCUCHA_SERVIDORES del reporte.
WS_LISTA = [u.strip() for u in os.environ.get("ESCUCHA_WS", "wss://api.mainnet-beta.solana.com,wss://solana-rpc.publicnode.com").split(",") if u.strip()]
MINUTOS = float(os.environ.get("ESCUCHA_MINUTOS", "340"))
# 26-nov (Fran: "lo ideal es no dejar de seguir el mercado"): dos turnos (a/b) que se solapan. SOLAPE_MIN antes de
# terminar, esta escucha dispara la del otro turno; cada turno escribe su propio archivo (ev_AAAAMMDD.tsv / ev_AAAAMMDD_b.tsv).
TURNO = os.environ.get("ESCUCHA_TURNO", "a")
SUFIJO = "" if TURNO == "a" else f"_{TURNO}"
SOLAPE_MIN = float(os.environ.get("ESCUCHA_SOLAPE_MIN", "20"))
SEGUIR_S = 90 * 60          # cuánto seguir un token tras la compra A
MAX_SEGUIDOS = 120          # tope de tokens seguidos a la vez (carga del RPC público)
DEBUG = int(os.environ.get("ESCUCHA_DEBUG", "0"))
POR_CONEXION = int(os.environ.get("ESCUCHA_POR_CONEXION", "45"))   # tokens seguidos por conexión T
CONEX_A = 4    # el RPC público da 429 con más de ~5 conexiones por IP (prueba 21-nov)
# 2-dic (Fran OK "corregir"): con 1 conexión T solo 46-62 % de los tokens con compra A tenían trades (sin_cupo 486/turno).
CONEX_T = int(os.environ.get("ESCUCHA_CONEX_T", "2"))
RUIDO_MAX = int(os.environ.get("ESCUCHA_RUIDO_MAX", "60"))  # notif./min (21-nov: con 120 hubo ~100 cortes 1002 en 5,5 h) por billetera; prueba 21-nov: 97k notif. en 7 min
# 27-nov (Fran OK "perfecto procede"): también se escuchan tokens que GeckoTerminal muestra en 50-100k de MC
# aunque no tengan A (grupo de control para compradores por minuto y reparto). Conexión propia X: no quita cupo a las A.
X_MAX = int(os.environ.get("ESCUCHA_X_MAX", "25"))      # tope de tokens sin A seguidos a la vez
SIN_AVISOS_S = int(os.environ.get("ESCUCHA_SIN_AVISOS_S", "0"))   # 29-nov: 0 = apagado. La causa real era publicnode (no "zombi"); con pocos tokens tranquilos reconectaba sin razón y dejaba la conexión X sin cupo
# 29-nov (Fran OK "si vamos observar en silencio"): tokens donde el consenso A (2+ operadores) ya vendió (quedan <2 dentro)
# se siguen 12 h en las conexiones X, en silencio (sin aviso), para estudiar cambio de tendencia. Cupo propio.
# Criterio: ~2 tokens/h cumplen (99 en 48 h, escucha 27-29 nov); la subida arranca en mediana ~7 h tras la venta (estudio
# consenso_vendieron_29nov) -> 12 h y cupo 20; X baja de 30 a 25 para no pasar de 45 suscripciones por conexión.
V_MAX = int(os.environ.get("ESCUCHA_V_MAX", "20"))
V_SEGUIR_S = 12 * 3600
X_CADA_S = 300                                           # cada cuánto se revisan las listas de GeckoTerminal
X_MC = (50e3, float(os.environ.get("ESCUCHA_X_MC_MAX", "500000")))  # 28-nov (Fran): no solo 50-100k; tramos de 50k hasta 500k (500k = criterio)
RALENTI_S = 2               # máx 1 fila de "trade" por token cada 2 s

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PSWAP = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
LLAB = "LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj"   # 28-nov (Fran OK): Raydium LaunchLab (bonk.fun y otros); antes la escucha no lo veía
CPMM = "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1R"   # Raydium CPMM (donde gradúan los de LaunchLab, p. ej. STEADY)
D_TRADE = bytes.fromhex("bddb7fd34ee661ee")   # sha256("event:TradeEvent")[:8]
import hashlib
D_BUY = hashlib.sha256(b"event:BuyEvent").digest()[:8]
D_SELL = hashlib.sha256(b"event:SellEvent").digest()[:8]

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s

def decodificar(logs, billetera=""):
    """Devuelve lista de dicts: dex, clave(mint|pool), compra(bool), usuario, precio_sol, sol, ts.
    28-nov: se sigue qué programa emite cada evento (pila de invoke), porque LaunchLab usa el mismo nombre TradeEvent que pump.fun."""
    out = []; pila = []
    for l in logs or []:
        if l.startswith("Program ") and " invoke [" in l:
            pila.append(l.split()[1]); continue
        if l.startswith("Program ") and (l.endswith(" success") or " failed" in l):
            if pila: pila.pop()
            continue
        if not l.startswith("Program data: "):
            continue
        prog = pila[-1] if pila else ""
        try:
            d = base64.b64decode(l[14:])
        except Exception:
            continue
        try:
            if prog == LLAB and d[:8] == D_TRADE and len(d) == 147:
                # Raydium LaunchLab TradeEvent (verificado 28-nov con 221 eventos reales, datos/pruebas/raydium.json):
                # pool(32) total_base_sell virtual_base virtual_quote real_base_before real_quote_before real_base_after
                # real_quote_after amount_in amount_out protocol_fee platform_fee share_fee creator_fee (u64) + direction(u8: 0 compra)
                pool = b58(d[8:40])
                v = struct.unpack_from("<13Q", d, 40); dirc = d[40 + 13 * 8]
                vbase, vquote, rb_after, rq_after, a_in, a_out = v[1], v[2], v[5], v[6], v[7], v[8]
                den = vbase - rb_after
                precio = ((vquote + rq_after) / 1e9) / (den / 1e6) if den > 0 else 0   # base 6 dec, quote SOL
                sol = a_in if dirc == 0 else a_out
                out.append(dict(dex="ll", clave=pool, compra=dirc == 0, usuario=billetera, precio=precio, sol=sol / 1e9, ts=int(time.time())))
            elif prog not in (LLAB, CPMM) and d[:8] == D_TRADE and len(d) >= 8 + 32 + 8 + 8 + 1 + 32 + 8 + 16:
                p = 8
                mint = b58(d[p:p+32]); p += 32
                sol, tok = struct.unpack_from("<QQ", d, p); p += 16
                compra = d[p] == 1; p += 1
                user = b58(d[p:p+32]); p += 32
                ts, = struct.unpack_from("<q", d, p); p += 8
                vsol, vtok = struct.unpack_from("<QQ", d, p)
                precio = (vsol / 1e9) / (vtok / 1e6) if vtok else 0
                out.append(dict(dex="pf", clave=mint, compra=compra, usuario=user, precio=precio, sol=sol / 1e9, ts=ts))
            elif d[:8] in (D_BUY, D_SELL) and len(d) >= 8 + 14 * 8 + 64:
                v = struct.unpack_from("<q13Q", d, 8)
                ts, base_amt, _, _, _, pbase, pquote, quote_amt = v[:8]
                p = 8 + 14 * 8
                pool = b58(d[p:p+32]); user = b58(d[p+32:p+64])
                precio = (pquote / 1e9) / (pbase / 1e6) if pbase else 0   # supone base 6 dec y quote WSOL
                out.append(dict(dex="ps", clave=pool, compra=d[:8] == D_BUY, usuario=user, precio=precio, sol=quote_amt / 1e9, ts=ts))
        except Exception:
            continue
    return out


class Conexion:
    """Una conexión websocket con hasta POR_CONEXION suscripciones (el RPC público corta si hay más)."""
    def __init__(self, padre, nombre, fijas):
        self.p = padre; self.nombre = nombre
        self.fijas = list(fijas)      # [("A", billetera)] fijas de esta conexión
        self.dinamicas = {}           # clave -> hasta_ts (tokens seguidos)
        self.ws = None; self.nid = 0; self.pend = {}; self.subs = {}; self.sid_de = {}
        self.iws = sum(map(ord, nombre)) % len(WS_LISTA)   # servidor actual de esta conexión

    def libre(self):
        return self.ws is not None and len(self.dinamicas) < POR_CONEXION

    async def pedir(self, metodo, params, que=None):
        self.nid += 1
        if que: self.pend[self.nid] = que
        await self.ws.send(json.dumps({"jsonrpc": "2.0", "id": self.nid, "method": metodo, "params": params}))

    async def sub(self, que):
        await self.pedir("logsSubscribe", [{"mentions": [que[1]]}, {"commitment": "confirmed"}], que)
        await asyncio.sleep(0.5)

    async def limpiar(self):
        ahora = time.time()
        for k, hasta in list(self.dinamicas.items()):
            if hasta < ahora:
                del self.dinamicas[k]; self.p.donde.pop(k, None)
                sid = self.sid_de.pop(k, None)
                if sid is not None:
                    self.subs.pop(sid, None)
                    await self.pedir("logsUnsubscribe", [sid])

    async def sesion(self, fin):
        async with websockets.connect(WS_LISTA[self.iws], ping_interval=20, ping_timeout=60, max_size=2**23) as ws:
            self.ws = ws; self.pend.clear(); self.subs.clear(); self.sid_de.clear()
            for q in self.fijas: await self.sub(q)
            for k in list(self.dinamicas): await self.sub(("T", k))
            ult = time.time(); self.ult_notif = time.time()
            while time.time() < fin:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=30)
                    await self.manejar(json.loads(raw))
                except asyncio.TimeoutError:
                    pass
                if time.time() - ult > 60:
                    ult = time.time(); await self.limpiar()
                # 29-nov (arreglo de medición): la conexión X quedaba "zombi" (abierta pero sin avisos): 89 de 182 tokens X
                # del 28-nov sin ningún trade (Fortnite2 Ht6Nz… x10 sin una fila). Si sigue tokens y no llega nada en
                # SIN_AVISOS_S, se fuerza la reconexión (correr() reconecta y vuelve a suscribir todo).
                if SIN_AVISOS_S > 0 and self.dinamicas and time.time() - self.ult_notif > SIN_AVISOS_S:
                    k = "zombi_" + self.nombre[0]; self.p.n[k] = self.p.n.get(k, 0) + 1
                    raise ConnectionError(f"sin avisos {SIN_AVISOS_S} s con {len(self.dinamicas)} tokens seguidos")

    async def manejar(self, msg):
        if "id" in msg and msg["id"] in self.pend:
            que = self.pend.pop(msg["id"])
            if "result" in msg:
                self.subs[msg["result"]] = que
                if que[0] == "T": self.sid_de[que[1]] = msg["result"]
                else: self.p.n["subsA"] += 1
            else:
                self.p.n["err"] += 1
                if self.p.n["err"] <= 5: print("error suscripción", self.nombre, que[0], msg.get("error"), flush=True)
            return
        if msg.get("method") == "eth_subscription" and (msg.get("params") or {}).get("error"):
            # 29-nov (arreglo de medición, prueba_decoder.yml): publicnode corta suscripciones con poco tráfico enviando
            # {"method":"eth_subscription","params":{"error":"Subscription timed out"}} (11 de 12 billeteras A en 10 min).
            # Antes se ignoraba y la billetera o el token quedaban sin escuchar el resto del turno. Se vuelve a suscribir.
            que = self.subs.pop(msg["params"].get("subscription"), None)
            self.p.n["sub_vencida"] = self.p.n.get("sub_vencida", 0) + 1
            if que and (que[0] == "A" or que[1] in self.dinamicas):
                try: await self.sub(que); self.p.n["resub"] = self.p.n.get("resub", 0) + 1
                except Exception: pass
            return
        if msg.get("method") != "logsNotification":
            return
        self.ult_notif = time.time()
        k = "notif_" + self.nombre; self.p.n[k] = self.p.n.get(k, 0) + 1   # 29-nov: control por conexión/servidor
        pr = msg["params"]; que = self.subs.get(pr["subscription"])
        if que: await self.p.notificacion(que, pr["result"]["value"])

    async def correr(self, fin):
        intentos = 0
        while time.time() < fin:
            t_ini = time.time()
            try:
                await self.sesion(fin); intentos = 0
            except Exception as ex:
                # 25-nov: si la sesión duró >2 min, el corte es nuevo: reintentar rápido. Antes el contador nunca se
                # reiniciaba y tras ~12 cortes cada reconexión esperaba 60 s (tarde 25-nov: 0-3 de 5 conexiones vivas).
                if time.time() - t_ini > 120: intentos = 0
                self.ws = None; intentos += 1
                self.p.caidas_srv[WS_LISTA[self.iws]] = self.p.caidas_srv.get(WS_LISTA[self.iws], 0) + 1
                if not str(ex).startswith("sin avisos") and not self.nombre.startswith("X"):   # 29-nov: X0/X1 fijas una en cada servidor (si rotan, pueden quedar las dos en publicnode)   # 29-nov: la reconexión por silencio no cambia de servidor (X0/X1 quedan uno en cada uno)
                    self.iws = (self.iws + 1) % len(WS_LISTA)
                if intentos <= 3 or intentos % 10 == 0:
                    print("conexión", self.nombre, "caída:", type(ex).__name__, str(ex)[:120], "reintento", intentos, flush=True)
                await asyncio.sleep(min(60, 5 * intentos))
            self.ws = None


class Escucha:
    def __init__(self):
        self.A = {}
        for r in csv.DictReader(open("datos/watchlist_A_oper.tsv"), delimiter="\t"):
            self.A[r["direccion"]] = r.get("operador") or r["direccion"][:6]
        # 26-nov (Fran): billeteras en observación (no son A). Un grupo = un operador. Filas O_compra / O_venta.
        self.OBS = set()
        if os.path.exists("datos/watchlist_obs.tsv"):
            for r in csv.DictReader(open("datos/watchlist_obs.tsv"), delimiter="\t"):
                if r["direccion"] not in self.A:
                    self.A[r["direccion"]] = r.get("operador") or r["direccion"][:6]
                    self.OBS.add(r["direccion"])
        os.makedirs("datos/escucha", exist_ok=True)
        ws_ = list(self.A)
        k = -(-len(ws_) // CONEX_A)
        self.conA = [Conexion(self, f"A{i}", [("A", w) for w in ws_[j:j + k]]) for i, j in enumerate(range(0, len(ws_), k))]
        self.conT = [Conexion(self, f"T{i}", []) for i in range(CONEX_T)]
        for c in self.conT: c.iws = 0   # 2-dic: T en mainnet-beta (publicnode no avisa algunos pools, 29-nov); rota si cae
        # 29-nov (arreglo de medición, prueba prueba_decoder.yml): publicnode aceptó suscripciones de pools X y no mandó
        # NINGÚN aviso (FZsPse… 0 en publicnode vs 242 en mainnet-beta en el mismo minuto; Fortnite2 0 filas en la escucha).
        # Cada token X se suscribe ahora en DOS conexiones, una por servidor; los duplicados se descartan por firma.
        self.conX = [Conexion(self, f"X{i}", []) for i in range(min(2, len(WS_LISTA)))] if X_MAX > 0 else []
        for i, c in enumerate(self.conX): c.iws = (len(WS_LISTA) - 1 - i) % len(WS_LISTA)
        self.visto = set()       # (firma, usuario, clave): el mismo evento llega por varias suscripciones
        self.cuenta = {}         # billetera -> notificaciones en la ventana actual
        self.ruidosas = set()    # billeteras con > RUIDO_MAX notificaciones en 5 min (bots): se dejan de escuchar
        self.donde = {}       # clave seguida -> Conexion
        self.ult_fila = {}
        self.minuto = {}; self.visto_min = set(); self.vistos_glob = set(); self.reparto_hecho = set()
        self.cons_hecho = set()
        self.compras_op = {}; self.ventas_op = {}; self.vend = {}   # clave -> operadores que compraron / vendieron; clave -> hasta (V)
        self.bsc_vistos = set()   # 29-nov (Fran OK "punto 3"): pools BSC de tendencia ya anotados
        self.caidas_srv = {}     # servidor -> caídas (25-nov)
        self.n = dict(subsA=0, A_compra=0, A_venta=0, O_compra=0, O_venta=0, trade=0, notif=0, err=0, sin_cupo=0, X_seguidos=0, X_sin_cupo=0, X_err=0)
        self.f = None; self.dia = None
        self._cargar_vendidos()

    def _cargar_vendidos(self):
        """Rehace el estado 'consenso A ya vendió' con los archivos de la escucha de los últimos 3 días (cada turno arranca de cero)."""
        import glob
        desde = time.time() - 48 * 3600   # compras/ventas A de 48 h; filas V vivas si ts + V_SEGUIR_S > ahora
        hoy = dt.datetime.now(dt.timezone.utc)
        dias = {(hoy - dt.timedelta(days=d)).strftime("%Y%m%d") for d in range(3)}
        for ruta in sorted(glob.glob("datos/escucha/ev_*.tsv")):
            if os.path.basename(ruta)[3:11] not in dias: continue
            try:
                for l in open(ruta, errors="replace"):
                    if "\tA_" not in l and "\tV_inicio\t" not in l: continue
                    c = l.rstrip("\n").split("\t")
                    if len(c) < 7: continue
                    try: ts = float(c[0])
                    except ValueError: continue
                    if ts < desde: continue
                    if c[2] == "V_inicio":
                        if ts + V_SEGUIR_S > time.time(): self.vend[c[6]] = max(self.vend.get(c[6], 0), ts + V_SEGUIR_S)
                        else: self.vend.setdefault(c[6], 0)   # ya seguido antes: no se repite
                    elif False: self.vend[c[6]] = max(self.vend.get(c[6], 0), ts + V_SEGUIR_S)
                    elif c[2] == "A_compra": self.compras_op.setdefault(c[6], set()).add(c[5])
                    elif c[2] == "A_venta": self.ventas_op.setdefault(c[6], set()).add(c[5])
            except Exception as ex:
                print("vendidos: no se pudo leer", ruta, ex, flush=True)
        self.cons_hecho |= {k for k, v in self.compras_op.items() if len(v) >= 2}   # ya eran consenso antes de este turno
        vivos = {k: h for k, h in self.vend.items() if h > time.time()}
        self.n["V_recuperados"] = len(vivos)
        for c in self.conX:
            for k, h in vivos.items(): c.dinamicas[k] = h
        if self.conX:
            for k in vivos: self.donde.setdefault(k, self.conX[0])
        print("vendidos recuperados:", len(vivos), "tokens con compras A en 48 h:", len(self.compras_op), flush=True)

    async def revisar_vendido(self, clave, dex, precio):
        """Consenso A = 2+ operadores compraron; 'ya vendió' = quedan menos de 2 sin ninguna venta (mismo criterio que consenso_A.py)."""
        if not self.conX or clave in self.vend: return
        comp = self.compras_op.get(clave, set())
        if len(comp) < 2 or len(comp - self.ventas_op.get(clave, set())) >= 2: return
        ahora = time.time()
        if sum(1 for h in self.vend.values() if h > ahora) >= V_MAX:
            self.n["V_sin_cupo"] = self.n.get("V_sin_cupo", 0) + 1; return
        self.vend[clave] = ahora + V_SEGUIR_S; self.n["V_seguidos"] = self.n.get("V_seguidos", 0) + 1
        self.donde.setdefault(clave, self.conX[0])
        self.escribir([round(ahora, 2), "", "V_inicio", dex, "", f"{len(comp)} operadores", clave, precio, "", ""])
        for c in self.conX:
            c.dinamicas[clave] = ahora + V_SEGUIR_S
            if c.ws is None: continue
            try: await c.sub(("T", clave))
            except Exception: self.n["X_err"] += 1

    def escribir(self, fila):
        # 16-dic: el ev_ del día llegaba a ~110 MB y GitHub rechaza archivos >100 MB; se parte en dos mitades
        # (00-12 UTC: ev_AAAAMMDD[_b].tsv; 12-24 UTC: ev_AAAAMMDD_t2[_b].tsv). basename[3:11] sigue siendo la fecha.
        ahora_ = dt.datetime.now(dt.timezone.utc)
        dia = ahora_.strftime("%Y%m%d") + ("_t2" if ahora_.hour >= 12 else "")
        if dia != self.dia:
            if self.f: self.f.close()
            ruta = f"datos/escucha/ev_{dia}{SUFIJO}.tsv"
            nuevo = not os.path.exists(ruta)
            self.f = open(ruta, "a", buffering=1); self.dia = dia
            if nuevo:
                self.f.write("recv_ts\tblock_ts\ttipo\tdex\tbilletera\toperador\tclave\tprecio_sol\tsol\tfirma\n")
        self.f.write("\t".join(str(x) for x in fila) + "\n")

    def _reparto(self, clave, t_compra):
        """26-nov (Fran): foto del reparto (RugCheck, gratis) EN el momento de la 1.ª compra A del token (solo pump.fun)."""
        try:
            req = urllib.request.Request(f"https://api.rugcheck.xyz/v1/tokens/{clave}/report", headers={"User-Agent": "desk-escucha"})
            rc = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception as e:
            rc = {"_error": str(e)[:60]}
        top = rc.get("topHolders") or []
        fila = [f"{t_compra:.3f}", f"{time.time():.3f}", clave, rc.get("creator") or "", rc.get("creatorBalance", ""),
                round(sum(float(h.get("pct") or 0) for h in top[:10]), 2), round(float((top[0].get("pct") if top else 0) or 0), 2),
                sum(1 for h in top if h.get("insider")), rc.get("graphInsidersDetected", ""), rc.get("totalHolders", ""),
                rc.get("totalMarketLiquidity", ""), rc.get("score_normalised", ""), rc.get("detectedAt", ""), rc.get("_error", "")]
        ruta = f"datos/escucha/reparto_compra_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d')}{SUFIJO}.tsv"
        nuevo = not os.path.exists(ruta)
        with open(ruta, "a", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            if nuevo:
                w.writerow(["t_compra", "t_foto", "clave", "creador", "saldo_creador", "top10_pct", "top1_pct", "n_insiders_top",
                            "insiders_grafo", "holders", "liq_usd", "score", "creado", "error"])
            w.writerow(fila)

    async def seguir(self, clave):
        c = self.donde.get(clave)
        if c:
            c.dinamicas[clave] = max(c.dinamicas.get(clave, 0), time.time() + SEGUIR_S); return   # no acorta los 48 h de V
        if clave.endswith("pump") and clave not in self.reparto_hecho and len(self.reparto_hecho) < 3000:
            self.reparto_hecho.add(clave)
            asyncio.get_running_loop().run_in_executor(None, self._reparto, clave, time.time())
        c = next((c for c in self.conT if c.libre()), None)
        if not c:
            self.n["sin_cupo"] += 1; return
        c.dinamicas[clave] = time.time() + SEGUIR_S; self.donde[clave] = c
        await c.sub(("T", clave))

    def _json(self, url):
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "desk-escucha"})
        return json.load(urllib.request.urlopen(req, timeout=20))

    def _bsc_candidatos(self):
        """29-nov (Fran OK "punto 3"): BSC no tiene escucha por websocket gratis. Se anotan los pools de tendencia BSC de
        GeckoTerminal (5m y 1h, páginas 1-2) con MC 50k-X_MC[1]; velas_escucha.py baja sus velas de 1 min (filas B_inicio)."""
        out = []
        for dur, pag in (("5m", 1), ("5m", 2), ("1h", 1), ("1h", 2)):
            try:
                d = self._json(f"https://api.geckoterminal.com/api/v2/networks/bsc/trending_pools?duration={dur}&page={pag}").get("data") or []
            except Exception:
                self.n["B_err"] = self.n.get("B_err", 0) + 1; time.sleep(2.5); continue
            for pl in d:
                at = pl.get("attributes") or {}; rel = pl.get("relationships") or {}
                mint = (((rel.get("base_token") or {}).get("data") or {}).get("id", "")).replace("bsc_", "")
                try: mc = float(at.get("market_cap_usd") or at.get("fdv_usd") or 0)
                except Exception: mc = 0
                if X_MC[0] <= mc <= X_MC[1] and at.get("address"):
                    out.append((at["address"], mc, f"gt_bsc_{dur}" + ("" if pag == 1 else f"_p{pag}"), mint))
            time.sleep(2.5)
        return out

    def _gt_candidatos(self):
        """Tokens sin A con MC entre 50k y X_MC[1] (500k desde 28-nov), gratis. La columna 6 de X_inicio dice de qué lista vino.
        29-nov (Fran OK "ook"): además de la página 1 de tendencia GeckoTerminal 5m/1h, las páginas 2 y 3 (gt_5m_p2…)
        y la tendencia de Jupiter 5m/1h (jup_5m, jup_1h; el pool se busca en DexScreener)."""
        out = []
        for dur in ("5m", "1h"):
            for pag in (1, 2, 3):
                origen = f"gt_{dur}" if pag == 1 else f"gt_{dur}_p{pag}"
                try:
                    d = self._json(f"https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?duration={dur}&page={pag}").get("data") or []
                except Exception:
                    self.n["X_err"] += 1; time.sleep(2.5); continue
                for pl in d:
                    at = pl.get("attributes") or {}; rel = pl.get("relationships") or {}
                    dex = ((rel.get("dex") or {}).get("data") or {}).get("id", "")
                    mint = (((rel.get("base_token") or {}).get("data") or {}).get("id", "")).replace("solana_", "")
                    try: mc = float(at.get("market_cap_usd") or at.get("fdv_usd") or 0)
                    except Exception: mc = 0
                    if not (X_MC[0] <= mc <= X_MC[1]): continue
                    if dex == "pump-fun": out.append((mint, "pf", mc, origen, mint))
                    elif dex == "pumpswap": out.append((at.get("address", ""), "ps", mc, origen, mint))
                time.sleep(2.5)
        vistos = {c[4] for c in out}
        resolver = []   # (mint, mc, origen): el pool real se busca en DexScreener (gratis, hasta 30 por llamada)
        for dur in ("5m", "1h"):
            try:
                lista = self._json(f"https://lite-api.jup.ag/tokens/v2/toptrending/{dur}?limit=100")
                self.n["jup_ok"] = self.n.get("jup_ok", 0) + 1
            except Exception:
                self.n["jup_err"] = self.n.get("jup_err", 0) + 1; continue
            for t in lista if isinstance(lista, list) else []:
                try: mc = float(t.get("mcap") or t.get("fdv") or 0)
                except Exception: mc = 0
                m = t.get("id") or ""
                if m and m not in vistos and X_MC[0] <= mc <= X_MC[1]:
                    resolver.append((m, mc, f"jup_{dur}")); vistos.add(m)
        # 29-nov (Fran "si"): listas de la web de pump.fun (API no oficial, gratis): en vivo y mayor MC.
        # Ojo: "complete=false" no garantiza que siga en la curva (AUTO tenía pool Raydium); por eso también va a DexScreener.
        for origen, ruta in (("pf_live", "coins/currently-live?limit=50&offset=0&includeNsfw=false"),
                             ("pf_mc", "coins?sort=market_cap&order=DESC&limit=50&offset=0&complete=false&includeNsfw=false")):
            try:
                lista = self._json("https://frontend-api-v3.pump.fun/" + ruta)
                self.n["pf_ok"] = self.n.get("pf_ok", 0) + 1
            except Exception:
                self.n["pf_err"] = self.n.get("pf_err", 0) + 1; continue
            for t in lista if isinstance(lista, list) else []:
                m = t.get("mint") or ""
                try: mc = float(t.get("usd_market_cap") or 0)
                except Exception: mc = 0
                if m and m not in vistos and X_MC[0] <= mc <= X_MC[1]:
                    resolver.append((m, mc, origen)); vistos.add(m)
        for a in range(0, len(resolver), 30):
            trozo = resolver[a:a + 30]
            try: pares = self._json("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(m for m, _, _ in trozo))
            except Exception:
                self.n["X_err"] += 1; continue
            mejor = {}
            for pr in pares if isinstance(pares, list) else []:
                m = ((pr.get("baseToken") or {}).get("address")) or ""
                liq = (pr.get("liquidity") or {}).get("usd") or 0
                if pr.get("dexId") in ("pumpswap", "pumpfun") and liq >= ((mejor.get(m) or {}).get("liquidity") or {}).get("usd", -1):
                    mejor[m] = pr
            for m, mc, origen in trozo:
                pr = mejor.get(m)
                if not pr: self.n["X_sin_pool_pump"] = self.n.get("X_sin_pool_pump", 0) + 1; continue   # Raydium/Meteora: la escucha no los decodifica
                if pr["dexId"] == "pumpswap": out.append((pr.get("pairAddress", ""), "ps", mc, origen, m))
                else: out.append((m, "pf", mc, origen, m))
            time.sleep(1)
        return out

    async def bucle_x(self, fin):
        while self.conX and time.time() < fin:
            await asyncio.sleep(X_CADA_S)
            c = self.conX[0]
            ahora = time.time()
            for k, h in list(c.dinamicas.items()):   # vencidos
                if h < ahora and self.donde.get(k) is c: self.donde.pop(k, None)
            try:
                bsc = await asyncio.to_thread(self._bsc_candidatos)
                for pool, mc, origen, mint in bsc:
                    if pool in self.bsc_vistos: continue
                    self.bsc_vistos.add(pool); self.n["B_inicio"] = self.n.get("B_inicio", 0) + 1
                    self.escribir([round(time.time(), 2), "", "B_inicio", "bsc", "", origen, pool, "", "", f"mc={mc:.0f};mint={mint}"])
            except Exception:
                self.n["B_err"] = self.n.get("B_err", 0) + 1
            try:
                cands = await asyncio.to_thread(self._gt_candidatos)
            except Exception:
                self.n["X_err"] += 1; continue
            for clave, dex, mc, dur, mint in cands:
                if not clave or clave in self.donde or clave in self.vend: continue   # ya seguido (por A o por X)
                # 29-nov: si la conexión está reconectando (ws None) el token igual entra: sesion() suscribe todas las dinámicas al conectar
                if sum(1 for k2, h in c.dinamicas.items() if h > ahora and k2 not in self.vend) >= X_MAX:
                    self.n["X_sin_cupo"] += 1; continue
                c.dinamicas[clave] = ahora + SEGUIR_S; self.donde[clave] = c
                self.n["X_seguidos"] += 1
                self.escribir([round(ahora, 2), "", "X_inicio", dex, "", dur, clave, "", "", f"mc={mc:.0f};mint={mint}"])
                if mint and mint not in self.reparto_hecho and len(self.reparto_hecho) < 3000:
                    self.reparto_hecho.add(mint)
                    asyncio.get_running_loop().run_in_executor(None, self._reparto, mint, ahora)
                for c2 in self.conX:
                    if c2 is not c: c2.dinamicas[clave] = ahora + SEGUIR_S
                    if c2.ws is None: continue
                    try: await c2.sub(("T", clave))
                    except Exception: self.n["X_err"] += 1

    async def notificacion(self, que, v):
        self.n["notif"] += 1
        if que[0] == "A":
            if que[1] in self.ruidosas:
                return
            self.cuenta[que[1]] = self.cuenta.get(que[1], 0) + 1
        if v.get("err"):
            return
        recv = round(time.time(), 2)
        firma = v.get("signature", "")
        if DEBUG and self.n["notif"] <= DEBUG:
            pd = [l[14:30] for l in v.get("logs") or [] if l.startswith("Program data: ")]
            progs = sorted({l.split()[1] for l in v.get("logs") or [] if l.startswith("Program ") and " invoke" in l})
            print("DEBUG", que[0], firma[:12], "progs", [x[:6] for x in progs], "data", pd[:4], flush=True)
        for e in decodificar(v.get("logs"), que[1] if que[0] == "A" else ""):
            if e["precio"] <= 0:
                continue
            if e["usuario"] in self.A:
                tipo = "A_compra" if e["compra"] else "A_venta"
                if e["usuario"] in self.OBS:
                    tipo = "O" + tipo[1:]
                self.n[tipo] += 1
                cl = (firma, e["usuario"], e["clave"], tipo)
                if cl in self.visto:
                    continue
                self.visto.add(cl)
                self.escribir([recv, e["ts"], tipo, e["dex"], e["usuario"], self.A[e["usuario"]], e["clave"], f"{e['precio']:.6g}", f"{e['sol']:.4f}", firma])
                if tipo == "A_compra":
                    ops = self.compras_op.setdefault(e["clave"], set()); ops.add(self.A[e["usuario"]])
                    # 29-nov (Fran OK): 2.º operador A distinto que compra -> fila C_consenso (consenso_A.py la pasa a seguimiento)
                    if len(ops) >= 2 and e["clave"] not in self.cons_hecho:
                        self.cons_hecho.add(e["clave"]); self.n["C_consenso"] = self.n.get("C_consenso", 0) + 1
                        self.escribir([recv, e["ts"], "C_consenso", e["dex"], e["usuario"], f"{len(ops)} operadores", e["clave"], f"{e['precio']:.6g}", f"{e['sol']:.4f}", firma])
                elif tipo == "A_venta":
                    self.ventas_op.setdefault(e["clave"], set()).add(self.A[e["usuario"]])
                    await self.revisar_vendido(e["clave"], e["dex"], f"{e['precio']:.6g}")
                if e["compra"]:
                    await self.seguir(e["clave"])
            elif que[0] == "T" and e["clave"] == que[1]:
                k = e["clave"]
                # 26-nov (Fran, estudio compradores únicos): resumen por minuto ANTES del ralentí, así no se pierde ninguno
                u = e.get("usuario") or ""
                if (firma, u, k) in self.visto_min:
                    continue   # 29-nov: el mismo trade llega por las dos conexiones X
                if True:
                    self.visto_min.add((firma, u, k))
                    a = self.minuto.setdefault(k, dict(c=set(), v=set(), sc=0.0, sv=0.0, nuevos=0, p=0.0, dex=e["dex"]))
                    if e["compra"]:
                        if u not in self.vistos_glob:
                            a["nuevos"] += 1; self.vistos_glob.add(u)
                        a["c"].add(u); a["sc"] += e["sol"]
                    else:
                        a["v"].add(u); a["sv"] += e["sol"]
                    a["p"] = e["precio"]
                if recv - self.ult_fila.get(k, 0) < RALENTI_S:
                    continue
                self.ult_fila[k] = recv
                self.n["trade"] += 1
                self.escribir([recv, e["ts"], "trade", e["dex"], e.get("usuario", ""), "", k, f"{e['precio']:.6g}", f"{e['sol']:.4f}", ""])

    async def reporte(self, fin):
        vuelta = 0
        relevo = False
        while time.time() < fin:
            await asyncio.sleep(60); vuelta += 1
            # 27-nov (Fran): menciones en canales públicos de Telegram (solo lectura). SOLTRENDING cada minuto, el resto cada 5.
            try:
                arg = [] if vuelta % 5 == 0 else ["SOLTRENDING"]
                subprocess.Popen([sys.executable, "scripts/telegram_menciones.py"] + arg,
                                 env=dict(os.environ, TG_OUT=f"datos/telegram/menciones_{TURNO}.tsv"))
            except Exception as e:
                print("telegram falló:", str(e)[:80], flush=True)
            ahora_m, self.minuto = self.minuto, {}
            if len(self.visto_min) > 200000: self.visto_min = set()
            for k, a in ahora_m.items():   # fila "min": compradores únicos del minuto (billetera = lista), operador = n vendedores
                self.escribir([f"{time.time():.3f}", "", "min", a["dex"], ",".join(sorted(a["c"])), len(a["v"]), k, f"{a['p']:.6g}", f"{a['sc']:.4f}",
                               f"nc={len(a['c'])};nv={len(a['v'])};nuevos={a['nuevos']};sv={a['sv']:.4f}"])
            if not relevo and time.time() >= fin - SOLAPE_MIN * 60 and os.environ.get("GH_TOKEN"):
                relevo = True
                otro = "b" if TURNO == "a" else "a"
                try:
                    req = urllib.request.Request(
                        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/escucha_A.yml/dispatches",
                        data=json.dumps({"ref": "main", "inputs": {"turno": otro}}).encode(), method="POST",
                        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json"})
                    urllib.request.urlopen(req, timeout=30).read()
                    open("/tmp/relevo_hecho", "w").write(otro)
                    print(f"relevo solapado: disparado turno {otro} ({SOLAPE_MIN:.0f} min antes de terminar)", flush=True)
                except Exception as e:
                    print("relevo solapado falló:", str(e)[:100], flush=True)
            for w, c in self.cuenta.items():
                if c > RUIDO_MAX and w not in self.ruidosas:
                    self.ruidosas.add(w)
                    print("ruidosa (deja de escucharse):", w, self.A.get(w), c, "notif/min", flush=True)
                    for con in self.conA:
                        con.fijas = [q for q in con.fijas if q[1] != w]
                        for sid, q in list(con.subs.items()):
                            if q[1] == w and con.ws is not None:
                                con.subs.pop(sid, None)
                                try: await con.pedir("logsUnsubscribe", [sid])
                                except Exception: pass
            self.cuenta = {}
            if vuelta % 15 == 0 and os.environ.get("GH_TOKEN"):  # 25-nov: guardián de escaneos cada 15 min (sin Claude)
                try:
                    r = await asyncio.to_thread(subprocess.run, [sys.executable, os.path.join(os.path.dirname(__file__), "guardian.py")],
                                                capture_output=True, text=True, timeout=60)
                    if "DISPARADA" in r.stdout: print("guardián:", r.stdout.strip(), flush=True)
                except Exception as e:
                    print("guardián falló:", str(e)[:80], flush=True)
            if vuelta % 5: continue
            if len(self.visto) > 200000: self.visto = set()
            vivas = sum(1 for c in self.conA + self.conT + self.conX if c.ws is not None)
            print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M"), f"conexiones vivas {vivas}/{len(self.conA)+len(self.conT)+len(self.conX)}, seguidos {len(self.donde)},", self.n,
                  "servidores", {u.split("//")[1][:22]: sum(1 for c in self.conA + self.conT if c.ws is not None and WS_LISTA[c.iws] == u) for u in WS_LISTA},
                  "caídas", {u.split("//")[1][:22]: n for u, n in self.caidas_srv.items()}, flush=True)

    async def correr(self):
        fin = time.time() + MINUTOS * 60
        tareas = []
        for c in self.conA + self.conT + self.conX:
            tareas.append(asyncio.create_task(c.correr(fin)))
            await asyncio.sleep(2)
        tareas.append(asyncio.create_task(self.reporte(fin)))
        tareas.append(asyncio.create_task(self.bucle_x(fin)))
        await asyncio.gather(*tareas)
        print("FIN", self.n, flush=True)


if __name__ == "__main__":
    asyncio.run(Escucha().correr())
