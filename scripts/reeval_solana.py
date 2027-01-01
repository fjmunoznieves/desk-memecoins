"""REEVALUADOR SOLANA AL MINUTO (pedido de Fran 28-nov, 23-dic, 31-dic; construido 1-ene-2027). Paper, solo registra, no opera.
Corre DENTRO del grabador (scripts/grabador_solana.py), igual que papel_vivo: recibe cada evento que el grabador ve en vivo
(create / buy / sell de la curva pump.fun, migrate, ps_buy / ps_sell de PumpSwap) y cada 60 s recorre TODOS los tokens seguidos.
Por token, con los trades grabados: MC actual (precio*1e9 en SOL y en USD), compradores distintos y nuevos (5 min), trades/min (5 min),
% del supply (1e9) comprado por los snipers (compras de los primeros 10 s, sin el creador) y cuánto conservan, % vendido por el creador
y compradores "externos" (ni creador, ni sniper, ni serial >= 20 tokens, el mismo conteo de seriales de papel_vivo).
Estados: seguido -> descartado (motivo) | seguido -> candidato -> (puede seguir hasta descartado).
  Descartes (pedidos por Fran en la tarea del 1-ene; CRITERIO, aún sin dato histórico que los respalde):
    inactivo      sin trades INACTIVO_MIN (45) min
    cae_50        MC actual < 50 % de su máximo visto
    creador_50    el creador vendió > 50 % de los tokens que compró
    snipers_20    los snipers conservan > 20 % del supply
  Candidato: la MISMA regla congelada de papel compradores (papel_vivo.py: token migrado, MC >= 0,05M USD, seriales < 10 % del SOL
    comprado, compradores nuevos 5 min > 100, trades/min 5 min > 150), evaluada cada 60 s con la ventana de los últimos 5 min en vez de
    solo en el instante del cruce. No hay regla nueva de entrada. Se anota también si papel_vivo lo detectó (pv_det).
Salida: reeval/<AAAA-MM-DD_HHMM>_<turno>.jsonl.gz en la rama datos-solana-min (API de GitHub, como pools/ y papel_vivo/), cada 5 min.
  Filas: {"ev":"estado",...} una por cambio de estado; {"ev":"foto",...} cada 5 min por token seguido/candidato con trades desde la foto
  anterior (los que no tuvieron trades no cambian y no se repiten).
Límites: tokens = sol/precio (precio de reservas después del trade, ~2 % de error); tokens adoptados (nacidos en otro turno) solo tienen
  compradores desde la adopción; su creador y snipers se completan con la historia que papel_vivo baja de la rama (gancho HIST).
Un error aquí nunca tumba el grabador: todo va en try/except con contador en n[...]."""
import collections, gzip, json, os, time, urllib.request, base64
import papel_vivo as PV
INACTIVO = float(os.environ.get("INACTIVO_MIN", 45)) * 60
CAE, CRE_MAX, SNIP_MAX, SNIP_S = 0.5, 50.0, 20.0, 10.0
SUPPLY = 1e9; CADA = 60; FOTO = 300
# Guarda de datos (medido offline 30-dic, 01-06 h): hay mints que no terminan en "pump" con precio 5e-10..1e-9 (MC 0,05-1 SOL) y snipers
# "comprando" 300-600 % del supply: no son la curva estándar de pump.fun (que nace en ~28 SOL de MC), su supply no es 1e9 y sus % no
# significan nada. Si el MC máximo visto no llega a 10 SOL (o los snipers "compran" > 100 % del supply) se sacan con motivo "fuera_de_curva" (no es regla de trading).
MC_CURVA_MIN = 10.0
MC_MIN = min(PV.NIV)                      # 0,05M USD (primer nivel de la regla congelada)
TURNO = os.environ.get("TURNO", "x"); REPO = os.environ.get("GITHUB_REPOSITORY", ""); GTOKEN = os.environ.get("GITHUB_TOKEN", "")
T0 = time.time()
LOCAL = os.environ.get("REEVAL_LOCAL", f"/tmp/reeval_{TURNO}.jsonl")
RUTA = f"reeval/{time.strftime('%Y-%m-%d_%H%M', time.gmtime(T0))}_{TURNO}.jsonl.gz"
n = collections.Counter()
TOK = {}          # mint -> Tok (seguido o candidato)
DESC = {}         # mint -> motivo (descartado: ya no se sigue; poda de memoria)
HIST = {}         # mint -> datos de nacimiento vistos en la historia de la rama (creador, t_nac, snipers, trades del creador)
_SOL = {"t": 0, "v": None, "src": ""}

class Tok:
    __slots__ = ("m", "sym", "cre", "tnac", "adop", "tini", "mig", "W", "sn", "qtr", "qnv", "p", "tp", "mcmax", "tlast", "ntr",
                 "nb", "ns", "solb", "sols", "est", "tcand", "act", "hist_ok", "rp", "nrech")
    def __init__(s, m, t):
        s.m = m; s.sym = ""; s.cre = None; s.tnac = None; s.adop = 0; s.tini = t; s.mig = None
        s.W = {}                      # billetera -> [t 1.ª compra, SOL comprado, tokens comprados, tokens vendidos]
        s.sn = set(); s.qtr = collections.deque(); s.qnv = collections.deque()
        s.p = None; s.tp = 0; s.mcmax = 0.0; s.tlast = t; s.ntr = s.nb = s.ns = 0; s.solb = s.sols = 0.0
        s.est = "seguido"; s.tcand = None; s.act = True; s.hist_ok = False; s.rp = None; s.nrech = 0

# ---------- precio SOL/USD (gratis, cacheado 10 min) ----------
def sol_usd(ahora=None):
    ahora = ahora or time.time()
    if _SOL["v"] and ahora - _SOL["t"] < 600: return _SOL["v"]
    if os.environ.get("REEVAL_OFFLINE"):
        _SOL.update(t=ahora, v=PV.solusd(ahora) if PV.SOLV else float(os.environ.get("SOL_USD", 130)), src="archivo"); return _SOL["v"]
    for url, f, src in (("https://api.coingecko.com/api/v3/simple/price?ids=solana&vs_currencies=usd", lambda d: d["solana"]["usd"], "coingecko"),
                        ("https://api.coinbase.com/v2/prices/SOL-USD/spot", lambda d: d["data"]["amount"], "coinbase")):
        try:
            v = float(f(json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "desk-reeval"}), timeout=10))))
            if 5 < v < 5000: _SOL.update(t=ahora, v=v, src=src); n["solusd_" + src] += 1; return v
        except Exception as e: n["solusd_error " + src] += 1
    v = _SOL["v"] or (PV.solusd(ahora) if PV.SOLV else 130.0)
    _SOL.update(t=ahora - 480, v=v, src=_SOL["src"] or "archivo")   # reintenta en 2 min
    return v

# ---------- entrada de eventos (O(1) por evento) ----------
def _precio_ok(k, p, t):
    """Filtro de precios mal leídos (medido offline 30-dic: pools de PumpSwap con par no WSOL dan precio ~1,7 = MC 1.700 M SOL, y un 2.º pool
    del mismo mint dio 328x el precio del pool principal). Se exige 1e-11 <= precio <= 1e-3 (MC 1M SOL) y, respecto del último precio
    aceptado, un salto de 0,2x a 5x por trade. Si llegan 20 precios seguidos rechazados y parecidos entre sí, se acepta el nuevo nivel."""
    if not p or not (1e-11 <= p <= 1e-3): return False
    if k.p and not (0.2 <= p / k.p <= 5):
        if k.rp and 0.5 <= p / k.rp <= 2: k.nrech += 1
        else: k.nrech = 1
        k.rp = p
        if k.nrech < 20: return False
        n["precio_nuevo_nivel"] += 1
    k.nrech = 0; k.rp = None
    return True
def agregar(d):
    ty = d.get("txType"); m = d.get("mint")
    if not m or m in DESC: return
    t = d.get("t") or d.get("ts") or time.time()
    k = TOK.get(m)
    if ty == "create":
        if k is None: k = TOK[m] = Tok(m, t); n["nuevos_create"] += 1
        k.cre = d.get("traderPublicKey"); k.tnac = min(t, k.tnac or t); k.sym = d.get("symbol") or ""; k.hist_ok = True
        k.adop = 0
        for w, x in k.W.items():   # trades que llegaron antes que el create
            if x[0] is not None and w != k.cre and x[0] <= k.tnac + SNIP_S: k.sn.add(w)
        mc = d.get("marketCapSol")
        if mc and not k.p: k.p = mc / 1e9; k.tp = t; k.mcmax = max(k.mcmax, mc)
        return
    if ty == "migrate":
        if k is not None: k.mig = k.mig or t; k.act = True
        return
    if ty not in ("buy", "sell", "ps_buy", "ps_sell"): return
    if k is None:
        k = TOK[m] = Tok(m, t); k.adop = 2 if ty.startswith("ps_") else 1; n["adoptados_" + ("ps" if k.adop == 2 else "curva")] += 1
    if ty.startswith("ps_") and not k.mig: k.mig = t
    p = d.get("precio"); sol = float(d.get("sol") or 0); w = d.get("trader")
    if not _precio_ok(k, p, t): n["precio_raro"] += 1; return
    compra = ty in ("buy", "ps_buy"); tok = sol / p if p else 0.0
    k.p = p; k.tp = t; k.tlast = t; k.ntr += 1; k.act = True; k.qtr.append(t)
    mc = p * 1e9
    if mc > k.mcmax: k.mcmax = mc
    x = k.W.get(w)
    if x is None:
        x = k.W[w] = [t if compra else None, 0.0, 0.0, 0.0]
        if compra: k.qnv.append(t)
    elif compra and x[0] is None: x[0] = t; k.qnv.append(t)
    if compra:
        k.nb += 1; k.solb += sol; x[1] += sol; x[2] += tok
        if k.tnac and w != k.cre and t <= k.tnac + SNIP_S: k.sn.add(w)
    else: k.ns += 1; k.sols += sol; x[3] += tok

def gancho_historia(d):
    """Lo llama papel_vivo._cargar_rama por cada línea de la historia (archivos de turnos anteriores en la rama). Guarda solo lo necesario
    para completar creador y snipers de los tokens adoptados: por mint, creador, t_nac y los trades (t, ±tokens) del creador y de los
    snipers. O(1) por línea."""
    ty = d.get("txType"); m = d.get("mint")
    if not m: return
    if ty == "create":
        h = HIST.get(m)
        if h is None and len(HIST) < 300000: HIST[m] = dict(cre=d.get("traderPublicKey"), tnac=d.get("t"), sym=d.get("symbol") or "", tr={})
        return
    h = HIST.get(m)
    if h is None or ty not in ("buy", "sell"): return
    w = d.get("trader"); t = d.get("t") or 0; p = d.get("precio")
    if not p or not (1e-11 <= p <= 1e-3): return
    tok = float(d.get("sol") or 0) / p
    if w == h["cre"] or (ty == "buy" and h["tnac"] and t <= h["tnac"] + SNIP_S) or w in h["tr"]:
        h["tr"].setdefault(w, []).append((t, tok if ty == "buy" else -tok, ty == "buy"))

# ---------- métricas ----------
def _ser_cache():
    cnt = PV.SNAP.get("c", {}); ts = PV.SNAP.get("ts", 0); cache = {}
    def es_serial(w):
        r = cache.get(w)
        if r is None:
            c = cnt.get(w, 0)
            if c < 20:
                fb = PV.FB.get(w)
                if fb and c + len(fb) >= 20: c += sum(1 for v in list(fb.values()) if v > ts)
            r = cache[w] = c >= 20
        return r
    return es_serial
def _completar_hist(k):
    """Token adoptado: creador y snipers desde la historia de la rama (trades ANTES de la adopción, para no contar dos veces)."""
    h = HIST.get(k.m)
    if h is None: return
    k.cre = h["cre"]; k.tnac = h["tnac"]; k.sym = k.sym or h["sym"]; k.hist_ok = True; n["adoptados_con_historia"] += 1
def _pos_hist(k, w):
    """(comprado, vendido) en tokens por w en la historia antes de que este turno empezara a seguir el token."""
    h = HIST.get(k.m) if k.adop else None
    if not h: return 0.0, 0.0
    b = s = 0.0
    for t, tok, es_compra in h["tr"].get(w, ()):
        if t < k.tini:
            if es_compra: b += tok
            else: s -= tok
    return b, s
def _snipers_hist(k):
    h = HIST.get(k.m) if k.adop else None
    if not h or not h["tnac"]: return set()
    return {w for w, L in h["tr"].items() if w != h["cre"] and any(es and t <= h["tnac"] + SNIP_S for t, _, es in L)}
def metricas(k, ahora, su, es_serial=None):
    while k.qtr and k.qtr[0] <= ahora - 300: k.qtr.popleft()
    while k.qnv and k.qnv[0] <= ahora - 300: k.qnv.popleft()
    mc = (k.p or 0) * 1e9
    r = dict(mc_sol=round(mc, 2), mc_usd=round(mc * su), mcmax_sol=round(k.mcmax, 2), compradores=sum(1 for x in k.W.values() if x[0] is not None),
             nuevos5=len(k.qnv), tpm5=round(len(k.qtr) / 5, 1), ntr=k.ntr, sol_compra=round(k.solb, 3), sol_venta=round(k.sols, 3))
    if k.adop and not k.hist_ok: _completar_hist(k)
    # creador
    if k.cre:
        x = k.W.get(k.cre, [None, 0, 0, 0]); hb, hs = _pos_hist(k, k.cre)
        cb, cs = x[2] + hb, x[3] + hs
        r["cre_vendio_pct"] = round(min(100.0, cs / cb * 100), 1) if cb > 0 else None
    else: r["cre_vendio_pct"] = None
    # snipers (primeros 10 s, sin el creador)
    if k.tnac:
        sn = k.sn | _snipers_hist(k); comp = cons = 0.0
        for w in sn:
            x = k.W.get(w, [None, 0, 0, 0]); hb, hs = _pos_hist(k, w)
            b = x[2] + hb; comp += b; cons += max(0.0, b - x[3] - hs)
        r.update(snipers=len(sn), snip_compra_pct=round(comp / SUPPLY * 100, 2), snip_conserva_pct=round(cons / SUPPLY * 100, 2))
    else: r.update(snipers=None, snip_compra_pct=None, snip_conserva_pct=None)
    if es_serial is not None:
        ext = 0
        for w, x in k.W.items():
            if x[0] is not None and w != k.cre and w not in k.sn and not es_serial(w): ext += 1
        r["externos"] = ext
    return r
def _serial_pct(k, es_serial):
    tot = ser = 0.0
    for w, x in k.W.items():
        if x[1] > 0:
            tot += x[1]
            if es_serial(w): ser += x[1]
    return ser / tot * 100 if tot else 100.0

# ---------- registro ----------
def _fila(d):
    with open(LOCAL, "a") as f: f.write(json.dumps(d, separators=(",", ":")) + "\n")
    n["filas"] += 1
def _estado(k, nuevo, motivo, ahora, r):
    _fila(dict(ev="estado", t=round(ahora, 1), tok=k.m, sym=k.sym, de=k.est, a=nuevo, motivo=motivo, adop=k.adop,
               edad_min=round((ahora - (k.tnac or k.tini)) / 60, 1), mig=1 if k.mig else 0, turno=TURNO, **r))
    n[f"{nuevo} {motivo}"] += 1; k.est = nuevo

# ---------- cada 60 s ----------
_ult_foto = [T0]
def tick(ahora=None):
    ahora = ahora or time.time(); su = sol_usd(ahora); foto = ahora - _ult_foto[0] >= FOTO - 1
    es_serial = _ser_cache(); n["ticks"] += 1; fuera = []
    for m, k in list(TOK.items()):
        try:
            if not k.act and not foto and ahora - k.tlast < INACTIVO: continue   # sin trades desde el último tick: nada cambió
            r = metricas(k, ahora, su, es_serial if foto and k.act else None)
            motivo = None
            if (k.mcmax and k.mcmax < MC_CURVA_MIN) or (r["snip_compra_pct"] or 0) > 100: motivo = "fuera_de_curva"   # guarda de datos, no regla: ver MC_CURVA_MIN
            elif ahora - k.tlast > INACTIVO: motivo = "inactivo"
            elif k.mcmax > 0 and r["mc_sol"] < CAE * k.mcmax: motivo = "cae_50"
            elif r["cre_vendio_pct"] is not None and r["cre_vendio_pct"] > CRE_MAX: motivo = "creador_50"
            elif r["snip_conserva_pct"] is not None and r["snip_conserva_pct"] > SNIP_MAX: motivo = "snipers_20"
            if motivo:
                _estado(k, "descartado", motivo, ahora, r); fuera.append(m); continue
            if k.est == "seguido" and k.mig and r["mc_usd"] >= MC_MIN * 1e6 and r["nuevos5"] > PV.NUEVOS_MIN and r["tpm5"] > PV.TPM_MIN \
                    and ahora - k.tini >= 300:   # ventana de 5 min completa en lo visto por este turno
                ser = _serial_pct(k, es_serial)
                if ser < PV.SER_MAX:
                    r.update(ser_pct=round(ser, 2), pv_det=1 if m in PV.DET else 0); k.tcand = ahora
                    _estado(k, "candidato", "regla_papel_compradores", ahora, r)
            if foto and k.act:
                if "externos" not in r: r = metricas(k, ahora, su, es_serial)
                _fila(dict(ev="foto", t=round(ahora, 1), tok=m, sym=k.sym, est=k.est, adop=k.adop, mig=1 if k.mig else 0,
                           edad_min=round((ahora - (k.tnac or k.tini)) / 60, 1), sol_usd=round(su, 2), **r)); n["fotos"] += 1
            if foto: k.act = False
        except Exception as e: n["token_error " + type(e).__name__] += 1
    for m in fuera:
        DESC[m] = TOK.pop(m).est; HIST.pop(m, None)
    if len(DESC) > 400000: DESC.clear()
    if foto: _ult_foto[0] = ahora
    n["seguidos_ahora"] = len(TOK); n["seguidos_max"] = max(n["seguidos_max"], len(TOK))
    n["candidatos_vivos"] = sum(1 for k in TOK.values() if k.est == "candidato")
    return foto

def subir():
    if not (REPO and GTOKEN) or not os.path.exists(LOCAL): return
    contenido = base64.b64encode(gzip.compress(open(LOCAL, "rb").read())).decode()
    cuerpo = {"message": f"reeval turno {TURNO}", "branch": "datos-solana-min", "content": contenido}
    try:
        try: cuerpo["sha"] = PV._api("GET", f"contents/{RUTA}?ref=datos-solana-min")["sha"]
        except Exception: pass
        PV._api("PUT", f"contents/{RUTA}", cuerpo); n["subidas"] += 1
    except Exception as e: n["subir_error " + type(e).__name__] += 1
