"""TOP 100 de billeteras por red (Solana, BSC, Robinhood), recalculado cada día (pedido Fran 1-ene: "actualiza todos los días la lista de
los 100 primeros, y ves extendiéndola a medida que ingresa alguien nuevo"; "seguir qué pasa con los 100 primeros así salgan").
Solo PAPEL y lectura de datos ya grabados: no opera, no firma, no usa llaves ni Helius.

FASE=agg  RED=sol|evm  RAW=<carpeta con AAAA-MM-DD/*.jsonl.gz>  AGG=<carpeta rama datos-top100>  DIAS=AAAA-MM-DD[,..]
    Resume cada día completo del grabador (solana_min / evm_min) a: pares billetera×token (compras/ventas en moneda de cotización
    y en tokens, 1.ª compra), estadística por billetera (operaciones, máx. operaciones en un minuto), datos por token (creador o
    símbolo = grupo, bloque/segundo de creación) y serie de precio del token en tramos de 15 s (primero/mín/máx/último).
FASE=rank AGG=<...> OUT=datos/top100
    Con los resúmenes: ranking diario, top100_AAAA-MM-DD.tsv (nunca se reescribe un día ya publicado), historico.tsv (nunca se borra
    una fila), medición contra el azar (cacheada por día en AGG/med) y xlsx.

REGLAS FIJADAS ANTES DE MEDIR (1-ene-2027, no se cambian sin OK de Fran; cada umbral dice si es dato o criterio):
  Puntaje   = ganancia REALIZADA en USD en la ventana móvil de 30 días anteriores al día (D-30..D-1): por cada token,
              ventas × min(1, comprados/vendidos) − compras × min(1, vendidos/comprados) (solo la parte comprada Y vendida en la
              ventana; v2: la v1 contaba ventas de tokens no comprados). Sin ventas no hay ganancia realizada. En Solana el
              creador del token no cuenta en su propio token.
  Mínimo    = 5 tokens distintos con ganancia realizada (criterio) y puntaje > 0. Ventana mínima 7 días de datos (criterio).
  Bots fuera (se excluyen del top y del azar):
     - granja: ≥10 tokens de un mismo grupo (Solana: mismo creador; BSC/RH: mismo símbolo; GT no trae el creador) [criterio del pedido]
     - bloque 0: compra en el bloque de creación en ≥3 tokens (Solana: ≤1 s después del 'create'; BSC/RH: primer bloque visto
       del token en el grabador, aproximado porque el grabador entra tarde) [criterio del pedido]
     - >120 operaciones en un mismo minuto [criterio del pedido]
     - exchange/agregador: >500 tokens distintos en 30 d (criterio; no hay lista verificada de exchanges) + datos/top100/excluir.tsv
     - v5 bot de volumen/lavado: compras >100.000 USD en 30 d y puntaje <5 % de las compras (criterio; auditoría 1-ene)
     - v5: si vendió ≥90 % de los tokens comprados, ganancia = ventas − compras en USD (caja), sin estimar cantidades
  Solana: solo mints '...pump' y fuera tokens con alguna operación >100 SOL (granjas/pools en otra moneda; lección 22-dic sol_bill).
  Medición (papel): el día D se arma el top solo con días anteriores. Entrada 20 USD en la 1.ª compra del día de una billetera del
     top por token (una por token y día), precio = 1.er tramo de 15 s que empieza ≥5 s después de su compra (latencia, criterio).
     Salida TP x2 / piso −50 % (se cobra al mínimo del tramo: huecos) / cierre a 24 h o último precio visto. Costo ida y vuelta 4 %
     (dato externo GitHub m3n4ce-dev ~4 %, supuesto para BSC/RH). Rug (mínimo ≤10 % de la entrada) o sin datos después = −20.
     Tramo con TP y piso a la vez = piso (conservador). v5: precio >1000x la entrada en 24 h = "dato_raro" (no suma, se cuenta). Granja = token de un grupo con ≥10 tokens en la ventana: "no cobrable",
     se muestra aparte y no suma. Limpios = clase limpio_* en datos/estudios/t150/resultado_lista_*.tsv.
     Azar: 1.000 sorteos por día de 100 billeteras (mismo filtro de elegibles, sin las del top), misma regla de entrada/salida.
     Vuelven: billeteras del top de D que ya estuvieron antes, salieron y reentraron; contra sorteos del mismo tamaño.
  v3 (1-ene, antes de entregar): en BSC/RH el grabador solo guarda tokens que el escaneo vio (MC 10k-10M) y al entrar baja sus
     últimos 300 trades: las compras ANTERIORES al avistamiento están condicionadas a que el token sobrevivió (sesgo de
     supervivencia, mismo error del 23-dic). La cifra principal BSC/RH usa solo compras con hora ≥ 1.er avistamiento del token en
     datos/universo_escaneos.tsv + universo_ligero*.tsv (top y azar igual). Solana no lo necesita (el grabador ve todo pump.fun).
"""
import os, sys, gzip, json, glob, csv, math, time, hashlib, collections, datetime as dt, urllib.request
import numpy as np

FASE = os.environ.get("FASE", "rank"); AGG = os.environ.get("AGG", "agg"); OUT = os.environ.get("OUT", "datos/top100")
VENT = 30; MIN_DIAS = int(os.environ.get("MIN_DIAS_PRUEBA", 7)); MIN_TOK = 5; TOP = 100
GRUPO_MAX = 10; B0_MAX = 3; OPM_MAX = 120; EXCH_TOK = 500; SOL_MAX_OP = 100.0; B0_SEG = 1.0
RARO = 1000.0   # v5: un precio >1000x la entrada dentro de 24 h se trata como dato roto (no suma; se cuenta aparte) [criterio]
CONS_TOK = 10; CONS_PCT = 0.60; CIERRE_PCT = 0.90; VOL_USD = 100000.0; VOL_PCT = 0.05
TRAMO = 15; RETRASO = 5; ENTRADA = 20.0; TP = 2.0; PISO = 0.5; RUG = 0.10; HORAS = 24; COSTO = 0.04; SORTEOS = 1000
REDES = ("solana", "bsc", "robinhood")
VERSION = "v5"  # v5: caja si vendió ~todo + bot de volumen (auditoría 1-ene: 9 de los 10 primeros de Solana eran un racimo de lavado ~1 M USD). v4  # v4: + sombras PHVA (salida espejo; ranking por consistencia). v3  # v3: medición BSC/RH solo con compras posteriores al 1.er avistamiento del token por el escaneo (sesgo de supervivencia)   # v1 (1-ene 17:41 UTC) contaba ventas de tokens no comprados (creador/transferidos): archivada en datos/top100/v1_con_error/

def h64(s):
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "little", signed=True)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

# ---------------------------------------------------------------- FASE agg
def agg_dia(red, raw, dia):
    files = sorted(glob.glob(f"{raw}/{dia}/*.jsonl.gz"))
    P = {}; OPS = collections.Counter(); OPM = collections.Counter(); TOK = {}; S = {}; vistos = set(); WM = {}; MM = {}
    crea = {}; b0c = []; grande = set(); n = 0; VT = collections.defaultdict(list)
    def tok(key, mint, red_):
        t = TOK.get(key)
        if t is None: t = TOK[key] = {"mint": mint, "red": red_, "grupo": "", "crea_t": 0.0, "minblk": 0}
        return t
    POOLS_OK = None
    if red == "sol":
        # v5 (auditoría 1-ene): un mint puede tener varios pools PumpSwap; algunos cotizan al revés o en otra moneda (precio ~1-2 en vez
        # de ~1e-7) y ensuciaban precios y montos. 1.ª pasada: por mint, pools con ≥10 % de sus trades; referencia = el de menor precio
        # mediano; se quedan los pools con mediana ≤10x la referencia (criterio).
        C = collections.Counter(); MU = collections.defaultdict(list)
        for f in files:
            try:
                for l in gzip.open(f, "rt"):
                    if '"ps_' not in l: continue
                    try: e = json.loads(l)
                    except ValueError: continue
                    if e.get("txType") not in ("ps_buy", "ps_sell") or not e.get("precio"): continue
                    k = (e.get("mint"), e.get("pool")); C[k] += 1
                    if len(MU[k]) < 400 or C[k] % 50 == 0: MU[k].append(e["precio"])
            except (EOFError, OSError, gzip.BadGzipFile): pass
        porm = collections.defaultdict(list)
        for (m, pl), c in C.items(): porm[m].append((pl, c, sorted(MU[(m, pl)])[len(MU[(m, pl)]) // 2]))
        POOLS_OK = set()
        for m, L in porm.items():
            tot = sum(c for _, c, _ in L); fuertes = [x for x in L if x[1] >= 0.1 * tot] or L
            ref = min(x[2] for x in fuertes)
            for pl, c, med in L:
                if med <= 10 * ref: POOLS_OK.add((m, pl))
        log("sol", dia, "pools PumpSwap", len(C), "aceptados", len(POOLS_OK))
    for f in files:
        try:
            for l in gzip.open(f, "rt"):
                try: e = json.loads(l)
                except ValueError: continue
                if red == "sol":
                    tp = e.get("txType", "")
                    if tp == "create":
                        m = e.get("mint", ""); cr = e.get("traderPublicKey") or ""
                        if m.endswith("pump") and cr:
                            t = tok(h64("solana:" + m), m, "solana"); t["grupo"] = cr; t["crea_t"] = float(e.get("t") or 0)
                        continue
                    if tp not in ("buy", "sell", "ps_buy", "ps_sell"): continue
                    m = e.get("mint", ""); p = e.get("precio") or 0; q = e.get("sol") or 0; w = e.get("trader") or ""
                    if not m.endswith("pump") or p <= 0 or q <= 0 or not w: continue
                    if tp.startswith("ps_") and (m, e.get("pool")) not in POOLS_OK: continue
                    k = (e.get("sig"), w, tp)
                    if k in vistos: continue
                    vistos.add(k)
                    if q > SOL_MAX_OP: grande.add(m)
                    red_ = "solana"; ts = float(e.get("t") or e.get("ts") or 0); b = tp.endswith("buy"); cant = q / p; blk = 0
                else:
                    k = e.get("id")
                    if not k or k in vistos: continue
                    vistos.add(k)
                    red_ = e.get("cadena"); m = (e.get("token") or "").lower(); w = (e.get("billetera") or "").lower()
                    try:
                        q = float(e.get("usd") or 0); p = float(e.get("precio_usd") or 0)
                        ts = dt.datetime.strptime(e["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC).timestamp()
                        b = e.get("tipo") == "buy"; cant = float(e.get("cant_hacia") if b else e.get("cant_desde") or 0); blk = int(e.get("bloque") or 0)
                    except (ValueError, TypeError, KeyError): continue
                    if red_ not in ("bsc", "robinhood") or not m or not w or q <= 0 or p <= 0 or cant <= 0: continue
                    t = tok(h64(red_ + ":" + m), m, red_)
                    if not t["grupo"]: t["grupo"] = (e.get("sym") or "").strip().lower()
                    if blk and (not t["minblk"] or blk < t["minblk"]): t["minblk"] = blk
                n += 1
                wh = h64(red_ + ":" + w); mh = h64(red_ + ":" + m)
                WM[wh] = w
                if mh not in TOK: tok(mh, m, red_)
                a = P.get((wh, mh))
                if a is None: a = P[(wh, mh)] = [0.0, 0.0, 0.0, 0.0, 0, 0.0, 0, 0, 0]  # bq bt sq st fts fpx nb ns fblk
                if b:
                    a[0] += q; a[1] += cant; a[6] += 1
                    if not a[4] or ts < a[4]: a[4] = ts; a[5] = p; a[8] = blk
                else:
                    a[2] += q; a[3] += cant; a[7] += 1; VT[(wh, mh)].append(int(ts))
                OPS[wh] += 1; OPM[(wh, int(ts // 60))] += 1
                bk = (mh, int(ts // TRAMO)); s = S.get(bk)
                if s is None: S[bk] = [ts, p, p, p, ts, p]   # t_primero p_primero min max t_ultimo p_ultimo
                else:
                    if ts < s[0]: s[0] = ts; s[1] = p
                    if p < s[2]: s[2] = p
                    if p > s[3]: s[3] = p
                    if ts >= s[4]: s[4] = ts; s[5] = p
        except (EOFError, OSError, gzip.BadGzipFile) as ex: log("archivo roto", f, ex)
    if red == "sol" and grande:
        malos = {h64("solana:" + m) for m in grande}
        P = {k: v for k, v in P.items() if k[1] not in malos}; S = {k: v for k, v in S.items() if k[0] not in malos}
        for mh in malos:
            if mh in TOK: TOK[mh]["grande"] = 1
    maxm = collections.Counter()
    for (wh, mi), c in OPM.items():
        if c > maxm[wh]: maxm[wh] = c
    d = f"{AGG}/{red}/{dia}"; os.makedirs(d, exist_ok=True)
    polvo = 0.005 if red == "sol" else 1.0   # pares con compras y ventas < 0,005 SOL / 1 USD no cuentan (criterio: polvo)
    ks = [k for k, a in P.items() if a[0] >= polvo or a[2] >= polvo]
    V = np.array([P[k] for k in ks], dtype=np.float64) if ks else np.zeros((0, 9))
    np.savez_compressed(f"{d}/pares.npz", wh=np.array([k[0] for k in ks], dtype=np.int64), mh=np.array([k[1] for k in ks], dtype=np.int64),
                        q=V[:, :4].astype(np.float32), fts=V[:, 4].astype(np.int64), fblk=V[:, 8].astype(np.int64))
    wl = list(OPS.keys())
    vw, vm, vt = [], [], []
    for (w_, m_), L in VT.items():
        for t_ in sorted(set(L))[:50]: vw.append(w_); vm.append(m_); vt.append(t_)
    np.savez_compressed(f"{d}/ventas.npz", wh=np.array(vw, dtype=np.int64), mh=np.array(vm, dtype=np.int64), ts=np.array(vt, dtype=np.int64))
    np.savez_compressed(f"{d}/billeteras.npz", wh=np.array(wl, dtype=np.int64), ops=np.array([OPS[w] for w in wl], dtype=np.int32),
                        maxmin=np.array([maxm[w] for w in wl], dtype=np.int32))
    sk = sorted(S.keys())
    np.savez_compressed(f"{d}/serie.npz", mh=np.array([k[0] for k in sk], dtype=np.int64), tramo=np.array([k[1] for k in sk], dtype=np.int64),
                        v=np.array([[S[k][1], S[k][2], S[k][3], S[k][5]] for k in sk], dtype=np.float64).reshape(-1, 4))
    with gzip.open(f"{d}/tokens.tsv.gz", "wt") as fo:
        fo.write("mh\tred\tmint\tgrupo\tcrea_t\tminblk\tgrande\n")
        for mh, t in TOK.items(): fo.write(f"{mh}\t{t['red']}\t{t['mint']}\t{t['grupo']}\t{t['crea_t']}\t{t['minblk']}\t{t.get('grande', 0)}\n")
    with gzip.open(f"{d}/mapa.tsv.gz", "wt") as fo:
        for wh, w in WM.items(): fo.write(f"{wh}\t{w}\n")
    json.dump({"dia": dia, "archivos": len(files), "operaciones": n, "pares": len(P), "pares_guardados": len(ks), "billeteras": len(WM), "tokens": len(TOK),
               "tramos": len(S), "excluidos_100sol": len(grande), "version": "v5", "hecho": dt.datetime.now(dt.UTC).isoformat()[:19]}, open(f"{d}/listo.json", "w"))
    open(f"{d}/v5.ok", "w").write("pools PumpSwap filtrados; ventas.npz\n")
    log(red, dia, "operaciones", n, "pares", len(P), "billeteras", len(WM), "tokens", len(TOK))

# ---------------------------------------------------------------- utilidades rank
def sol_usd_serie():
    f = f"{OUT}/sol_usd.tsv"; S = {}
    if os.path.exists(f):
        for r in csv.DictReader(open(f), delimiter="\t"): S[r["dia"]] = float(r["usd"])
    fuentes = (("https://api.coingecko.com/api/v3/coins/solana/market_chart?vs_currency=usd&days=90&interval=daily",
                lambda j: [(dt.datetime.fromtimestamp(x[0] / 1000, dt.UTC).strftime("%Y-%m-%d"), x[1]) for x in j["prices"]]),
               ("https://api.exchange.coinbase.com/products/SOL-USD/candles?granularity=86400",
                lambda j: [(dt.datetime.fromtimestamp(x[0], dt.UTC).strftime("%Y-%m-%d"), x[4]) for x in j]))
    for u, fn in fuentes:
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=30))
            nuevos = fn(j)
            for dia, v in nuevos:
                if 5 < float(v) < 5000 and dia not in S: S[dia] = round(float(v), 4)
            log("SOL/USD", u.split("/")[2], len(nuevos)); break
        except Exception as ex: log("SOL/USD falla", u.split("/")[2], str(ex)[:80])
    with open(f, "w") as fo:
        fo.write("dia\tusd\n")
        for k in sorted(S): fo.write(f"{k}\t{S[k]}\n")
    return S

def cargar_clases():
    C = {}
    for f in sorted(glob.glob("datos/estudios/t150/resultado_lista_*.tsv")):
        try:
            for r in csv.DictReader(open(f), delimiter="\t"):
                c = (r.get("clase") or "").strip()
                if c: C[((r.get("cadena") or "").lower(), (r.get("token") or "").strip().lower() if r.get("cadena") != "solana" else (r.get("token") or "").strip())] = c
        except Exception: pass
    return C

def dias_de(red):
    return sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(f"{AGG}/{red}/*/listo.json"))

class Red:
    """Resúmenes de una red ('solana', 'bsc', 'robinhood'); carga perezosa por día (solo la ventana), montos en USD."""
    def __init__(self, red, solusd):
        self.red = red; self.fuente = "sol" if red == "solana" else "evm"; self.solusd = solusd
        self.dias = dias_de(self.fuente); self.P = {}; self.W = {}; self.T = {}; self.ser = {}; self.tk_dia = set()
    def tokens(self, d):
        if d in self.tk_dia: return
        self.tk_dia.add(d)
        for r in csv.DictReader(gzip.open(f"{AGG}/{self.fuente}/{d}/tokens.tsv.gz", "rt"), delimiter="\t"):
            if r["red"] != self.red: continue
            mhh = int(r["mh"]); t = self.T.get(mhh)
            if t is None: self.T[mhh] = {"mint": r["mint"], "grupo": r["grupo"], "crea_t": float(r["crea_t"] or 0), "minblk": int(r["minblk"] or 0)}
            else:
                if r["grupo"] and not t["grupo"]: t["grupo"] = r["grupo"]
                if float(r["crea_t"] or 0) and not t["crea_t"]: t["crea_t"] = float(r["crea_t"])
                mb = int(r["minblk"] or 0)
                if mb and (not t["minblk"] or mb < t["minblk"]): t["minblk"] = mb
    def pares(self, d):
        if d not in self.P:
            self.tokens(d)
            z = np.load(f"{AGG}/{self.fuente}/{d}/pares.npz"); wh = z["wh"]; mh = z["mh"]; q = z["q"].astype(np.float64)
            if self.fuente == "evm":
                pref = np.array([self.T.get(int(m)) is not None for m in np.unique(mh)])
                um = np.unique(mh); ok = np.isin(mh, um[pref]); wh, mh, q = wh[ok], mh[ok], q[ok]; fts = z["fts"][ok]; fblk = z["fblk"][ok]
            else: fts = z["fts"]; fblk = z["fblk"]
            if self.red == "solana":
                u = self.solusd.get(d) or self.solusd.get(max([k for k in self.solusd if k <= d], default=""), None)
                if not u: raise SystemExit(f"sin precio SOL/USD para {d}")
                q[:, 0] *= u; q[:, 2] *= u
            self.P[d] = (wh, mh, q, fts, fblk)
            zb = np.load(f"{AGG}/{self.fuente}/{d}/billeteras.npz"); self.W[d] = (zb["wh"], zb["maxmin"])
        return self.P[d]
    def soltar(self, antes):
        for k in [k for k in self.P if k < antes]: self.P.pop(k, None); self.W.pop(k, None)
        for k in [k for k in self.ser if k < antes]: self.ser.pop(k, None)
    def ventas(self, d, ws):
        f = f"{AGG}/{self.fuente}/{d}/ventas.npz"; V = collections.defaultdict(list)
        if not os.path.exists(f): return None
        z = np.load(f); ok = np.isin(z["wh"], ws)
        for w, m, t in zip(z["wh"][ok], z["mh"][ok], z["ts"][ok]): V[(int(w), int(m))].append(int(t))
        return V
    def serie(self, d):
        if d not in self.ser:
            f = f"{AGG}/{self.fuente}/{d}/serie.npz"
            if not os.path.exists(f): return None
            z = np.load(f); self.ser[d] = (z["mh"], z["tramo"], z["v"])
        return self.ser[d]

def ranking(R, D):
    """Top de la red para el día D con los días [D-30, D-1]. Devuelve (filas, elegibles, stats, tokens_granja) o None."""
    d0 = (dt.date.fromisoformat(D) - dt.timedelta(days=VENT)).isoformat()
    ven = [d for d in R.dias if d0 <= d < D]
    if len(ven) < MIN_DIAS: return None
    X = [R.pares(d) for d in ven]
    wh = np.concatenate([x[0] for x in X]); mh = np.concatenate([x[1] for x in X]); q = np.concatenate([x[2] for x in X])
    fts = np.concatenate([x[3] for x in X]); fblk = np.concatenate([x[4] for x in X])
    o = np.lexsort((mh, wh)); wh, mh, q, fts, fblk = wh[o], mh[o], q[o], fts[o], fblk[o]
    nuevo = np.ones(len(wh), bool); nuevo[1:] = (wh[1:] != wh[:-1]) | (mh[1:] != mh[:-1]); ini = np.flatnonzero(nuevo)
    S = np.add.reduceat(q, ini, axis=0) if len(ini) else np.zeros((0, 4))
    f2 = np.where(fts > 0, fts, np.iinfo(np.int64).max); F = np.minimum.reduceat(f2, ini) if len(ini) else np.zeros(0, np.int64)
    b2 = np.where(fblk > 0, fblk, np.iinfo(np.int64).max); FB = np.minimum.reduceat(b2, ini) if len(ini) else np.zeros(0, np.int64)
    W = wh[ini]; M = mh[ini]
    bq, bt, sq, st = S[:, 0], S[:, 1], S[:, 2], S[:, 3]
    # datos por token (una vez por token único)
    um, mi = np.unique(M, return_inverse=True); mi = mi.ravel()
    gcod = {}; g_u = np.zeros(len(um), np.int64); ct_u = np.zeros(len(um)); mb_u = np.zeros(len(um), np.int64); cr_u = np.zeros(len(um), np.int64)
    for i, m in enumerate(um):
        t = R.T.get(int(m)) or {}
        g = t.get("grupo") or ""
        if g:
            g_u[i] = gcod.setdefault(g, len(gcod) + 1)
            if R.red == "solana": cr_u[i] = h64("solana:" + g)
        ct_u[i] = t.get("crea_t", 0.0); mb_u[i] = t.get("minblk", 0)
    grupo = g_u[mi]
    creador = (cr_u[mi] != 0) & (cr_u[mi] == W)   # v2: el creador vendiendo su propio token no es ganancia de trading
    real = (bt > 0) & (sq > 0) & (st > 0) & ~creador
    # v2 (corrección 1-ene antes de entregar): solo cuenta la parte vendida que fue comprada en la ventana:
    # ventas × min(1, comprados/vendidos) − compras × min(1, vendidos/comprados)
    frac_v = np.minimum(1.0, np.divide(bt, st, out=np.zeros_like(st), where=st > 0))
    frac_c = np.minimum(1.0, np.divide(st, bt, out=np.zeros_like(st), where=bt > 0))
    # v5: si vendió ≥90 % de lo comprado se usa la caja (ventas − compras): la cantidad de tokens estimada con el precio es ruidosa
    rz = np.where(real, np.where(st >= CIERRE_PCT * bt, sq - bq, sq * frac_v - bq * frac_c), 0.0)
    nuevo_w = np.ones(len(W), bool); nuevo_w[1:] = W[1:] != W[:-1]; wi = np.cumsum(nuevo_w) - 1; uw = W[nuevo_w]
    punt = np.bincount(wi, weights=rz, minlength=len(uw)); ntok = np.bincount(wi, weights=real, minlength=len(uw))
    gan = np.bincount(wi, weights=np.where(rz > 0, rz, 0), minlength=len(uw)); per = np.bincount(wi, weights=np.where(rz < 0, rz, 0), minlength=len(uw))
    todos = np.bincount(wi, minlength=len(uw)); compras = np.bincount(wi, weights=bq, minlength=len(uw))
    if R.red == "solana":
        ct = ct_u[mi]; Ff = F.astype(np.float64); b0 = (ct > 0) & (bt > 0) & (Ff >= ct - 0.5) & (Ff <= ct + B0_SEG)
    else:
        mb = mb_u[mi]; b0 = (mb > 0) & (FB == mb) & (bt > 0)
    nb0 = np.bincount(wi, weights=b0, minlength=len(uw))
    gmax = np.zeros(len(uw))
    okg = grupo != 0
    if okg.any():
        ug, cg = np.unique(np.stack([wi[okg], grupo[okg]], 1), axis=0, return_counts=True); np.maximum.at(gmax, ug[:, 0], cg)
    tam = np.bincount(g_u[g_u > 0], minlength=len(gcod) + 1) if len(gcod) else np.zeros(1, int)
    granja_tok = set(int(x) for x in um[(g_u > 0) & (tam[g_u] >= GRUPO_MAX)])
    opm = set()
    for d in ven:
        a, mx = R.W[d]; opm.update(int(x) for x in a[mx > OPM_MAX])
    excl = set(); fx = f"{OUT}/excluir.tsv"
    if os.path.exists(fx):
        for r in csv.DictReader(open(fx), delimiter="\t"):
            if (r.get("red") or "") == R.red: excl.add(clave(R.red, r.get("billetera") or ""))
    malas = np.isin(uw, np.fromiter(opm | excl, dtype=np.int64)) if (opm or excl) else np.zeros(len(uw), bool)
    volb = (compras > VOL_USD) & (punt < VOL_PCT * compras)   # bot de volumen / lavado (criterio v5)
    bot = (gmax >= GRUPO_MAX) | (nb0 >= B0_MAX) | (todos > EXCH_TOK) | malas | volb
    eleg = (~bot) & (ntok >= MIN_TOK)
    orden = np.argsort(-punt, kind="stable")
    top = [i for i in orden if eleg[i] and punt[i] > 0][:TOP]
    # SOMBRA C (PHVA 1-ene, fijada antes de medir): consistencia = ≥10 tokens realizados y ≥60 % ganadores (criterio)
    nwin = np.bincount(wi, weights=(rz > 0) & real, minlength=len(uw))
    cons = eleg & (ntok >= CONS_TOK) & (nwin >= CONS_PCT * np.maximum(ntok, 1))
    topc = [int(uw[i]) for i in orden if cons[i] and punt[i] > 0][:TOP]
    st = {"ventana": f"{ven[0]}..{ven[-1]}", "dias": len(ven), "billeteras": int(len(uw)), "bots": int(bot.sum()),
          "bot_granja": int((gmax >= GRUPO_MAX).sum()), "bot_bloque0": int((nb0 >= B0_MAX).sum()), "bot_opm": int(np.isin(uw, np.fromiter(opm, dtype=np.int64)).sum()) if opm else 0,
          "bot_exchange": int((todos > EXCH_TOK).sum()), "bot_volumen": int(volb.sum()), "elegibles": int(eleg.sum()), "tokens_granja": len(granja_tok)}
    filas = [dict(wh=int(uw[i]), puntaje=float(punt[i]), tokens=int(ntok[i]), ganancia=float(gan[i]), perdida=float(per[i]), operados=int(todos[i])) for i in top]
    st["consistentes"] = int(cons.sum())
    return filas, set(int(x) for x in uw[eleg]), st, granja_tok, topc

def clave(red, b):
    b = b.strip(); return h64(red + ":" + (b if red == "solana" else b.lower()))

def direcciones(R, whs):
    whs = set(whs); out = {}
    for d in reversed(R.dias):
        falta = whs - set(out)
        if not falta: break
        for l in gzip.open(f"{AGG}/{R.fuente}/{d}/mapa.tsv.gz", "rt"):
            a, b = l.rstrip("\n").split("\t", 1); a = int(a)
            if a in falta: out[a] = b
    return out

# ---------------------------------------------------------------- medición de un día
class Eval:
    def __init__(self, R, D):
        sig = (dt.date.fromisoformat(D) + dt.timedelta(days=1)).isoformat(); self.ok = sig in R.dias
        self.S = {}; self.cache = {}
        if not self.ok: return
        partes = collections.defaultdict(list)
        for d in (D, sig):
            s = R.serie(d)
            if s is None: self.ok = False; return
            mh, tr, v = s
            if len(mh) == 0: continue
            cortes = np.flatnonzero(np.diff(mh)) + 1; ini = np.r_[0, cortes]; fin = np.r_[cortes, len(mh)]
            for a, b in zip(ini, fin): partes[int(mh[a])].append((tr[a:b], v[a:b]))
        for k, L in partes.items():
            tr = np.concatenate([x[0] for x in L]); v = np.concatenate([x[1] for x in L]); o = np.argsort(tr, kind="stable")
            self.S[k] = (tr[o], v[o])
    def espejo(self, mh, ts, tv):
        """Salida espejo: vende cuando la billetera copiada vende (1.er tramo ≥5 s después de su venta), sin TP ni piso;
        rug (mínimo ≤10 % antes de salir) o sin datos = −20; si no vende en 24 h, cierre a 24 h."""
        k = ("e", mh, int(ts), int(tv or 0))
        if k in self.cache: return self.cache[k]
        s = self.S.get(mh); r = ("sin_datos", -ENTRADA)
        if s is not None:
            tr, v = s; t0 = math.ceil((ts + RETRASO) / TRAMO); fin = int((ts + HORAS * 3600) // TRAMO)
            if tv and tv < ts + HORAS * 3600: fin = min(fin, math.ceil((tv + RETRASO) / TRAMO))
            i = int(np.searchsorted(tr, t0)); j = int(np.searchsorted(tr, fin, side="right"))
            if i < j:
                e = v[i, 0]; mn = v[i:j, 1].copy(); mn[0] = min(e, v[i, 3])
                if v[i:j, 2].max() > RARO * e: self.cache[k] = ("dato_raro", 0.0); return self.cache[k]
                if mn.min() <= e * RUG: r = ("rug", -ENTRADA)
                else: r = ("espejo" if tv and tv < ts + HORAS * 3600 else "cierre", ENTRADA * (v[j - 1, 3] / e) * (1 - COSTO) - ENTRADA)
        self.cache[k] = r; return r
    def res(self, mh, ts):
        k = (mh, int(ts))
        if k in self.cache: return self.cache[k]
        s = self.S.get(mh); r = ("sin_datos", -ENTRADA)
        if s is not None:
            tr, v = s; t0 = math.ceil((ts + RETRASO) / TRAMO); fin = int((ts + HORAS * 3600) // TRAMO)
            i = int(np.searchsorted(tr, t0)); j = int(np.searchsorted(tr, fin, side="right"))
            if i < j:
                e = v[i, 0]; mn = v[i:j, 1].copy(); mx = v[i:j, 2].copy()
                mn[0] = min(e, v[i, 3]); mx[0] = max(e, v[i, 3])   # 1.er tramo: solo precio de entrada y cierre del tramo
                if mx.max() > RARO * e: self.cache[k] = ("dato_raro", 0.0); return self.cache[k]
                hp = np.flatnonzero(mn <= e * PISO); ht = np.flatnonzero(mx >= e * TP)
                ip = int(hp[0]) if len(hp) else 10**9; it = int(ht[0]) if len(ht) else 10**9
                if ip < 10**9 and ip <= it:
                    x = mn[ip] / e
                    r = ("rug", -ENTRADA) if x <= RUG else ("piso", ENTRADA * x * (1 - COSTO) - ENTRADA)
                elif it < 10**9: r = ("tp", ENTRADA * TP * (1 - COSTO) - ENTRADA)
                else: r = ("cierre", ENTRADA * (v[j - 1, 3] / e) * (1 - COSTO) - ENTRADA)
        self.cache[k] = r; return r

def cargar_avist():
    A = {}
    for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        if not os.path.exists(f): log("falta", f); continue
        for r in csv.DictReader(open(f), delimiter="\t"):
            c = r.get("cadena")
            if c not in ("bsc", "robinhood"): continue
            try: t = int(float(r["ts"]))
            except (ValueError, TypeError, KeyError): continue
            k = (c, (r.get("token") or "").lower())
            if t < A.get(k, 1 << 62): A[k] = t
    log("avistamientos BSC/RH", len(A)); return A

def medir_dia(R, D, top_wh, eleg, vuelven, granja_tok, clases, avist, topc):
    """Entradas del top de D vs 1.000 sorteos de billeteras elegibles (sin el top). Sombras: salida espejo y top por consistencia."""
    E = Eval(R, D)
    if not E.ok: return None
    sig = (dt.date.fromisoformat(D) + dt.timedelta(days=1)).isoformat()
    wsel = np.fromiter(eleg | set(top_wh) | set(topc), dtype=np.int64)
    V0 = R.ventas(D, wsel); V1 = R.ventas(sig, wsel)
    if V0 is None or V1 is None: log(R.red, D, "sin ventas.npz: no se mide"); return None
    VT = collections.defaultdict(list)
    for V in (V0, V1):
        for k, L in V.items(): VT[k] += L
    def tventa(w, m, t):
        L = VT.get((w, m))
        if not L: return 0
        x = [y for y in L if y > t]
        return min(x) if x else 0
    wh, mh, q, fts, _ = R.pares(D); compra = q[:, 1] > 0
    AV = {}
    def visible(m, t):   # BSC/RH: la compra tiene que ser posterior al 1.er avistamiento del token por el escaneo
        if R.red == "solana": return True
        if m not in AV: AV[m] = avist.get((R.red, (R.T.get(m) or {}).get("mint", "")), 1 << 62)
        return t >= AV[m]
    todos_w = eleg | set(top_wh)
    el = np.isin(wh, np.fromiter(todos_w, dtype=np.int64)) & compra & (fts > 0)
    B = collections.defaultdict(list)
    for w, m, t in zip(wh[el], mh[el], fts[el]): B[int(w)].append((int(m), int(t)))
    LIM = {}
    def limpio(m):
        if m not in LIM: LIM[m] = clases.get((R.red, (R.T.get(m) or {}).get("mint", ""))) or ""
        return LIM[m].startswith("limpio")
    def entradas(ws, todas=False):
        e = {}
        for w in ws:
            for m, t in B.get(w, ()):
                if not todas and not visible(m, t): continue
                if m not in e or t < e[m][0]: e[m] = (t, w)
        return e
    CNT = [0, 0]
    def neto(e, esp=False):
        tot = 0.0; lim = 0.0; CNT[0] = CNT[1] = 0
        for m, (t, w) in e.items():
            if m in granja_tok: continue
            r = (E.espejo(m, t, tventa(w, m, t)) if esp else E.res(m, t))[1]; tot += r; CNT[0] += 1
            if limpio(m): lim += r; CNT[1] += 1
        return tot, lim
    et = entradas(top_wh, todas=True) if R.red != "solana" else {}; filas = []
    def fila(m, t, w, vis, conj):
        tipo, r = E.res(m, t); te, re_ = E.espejo(m, t, tventa(w, m, t))
        return [D, R.red, (R.T.get(m) or {}).get("mint", ""), str(w), int(t), tipo, round(r, 2), int(m in granja_tok), int(limpio(m)), int(w in vuelven), vis, te, round(re_, 2), conj]
    # 'visible' = 1.ª compra del top posterior al avistamiento (puede ser otra billetera/hora que la 1.ª absoluta)
    for m, (t, w) in sorted(et.items(), key=lambda x: x[1][0]): filas.append(fila(m, t, w, 0, "top"))
    for m, (t, w) in sorted(entradas(top_wh).items(), key=lambda x: x[1][0]): filas.append(fila(m, t, w, 1, "top"))
    for m, (t, w) in sorted(entradas(topc).items(), key=lambda x: x[1][0]): filas.append(fila(m, t, w, 1, "consistencia"))
    pool = np.array(sorted(eleg - set(top_wh)), dtype=np.int64)
    rng = np.random.default_rng(int(hashlib.md5(f"{R.red}{D}".encode()).hexdigest()[:8], 16))
    az, azl, azv, aze, azel, azn, aznl = [], [], [], [], [], [], []; k = len(vuelven)
    for _ in range(SORTEOS):
        if len(pool) == 0: az.append(0.0); azl.append(0.0); azv.append(0.0); aze.append(0.0); azel.append(0.0); azn.append(0); aznl.append(0); continue
        s = rng.choice(pool, size=min(TOP, len(pool)), replace=False)
        ee = entradas(int(x) for x in s)
        a, b = neto(ee); az.append(round(a, 2)); azl.append(round(b, 2)); azn.append(CNT[0]); aznl.append(CNT[1])
        a, b = neto(ee, esp=True); aze.append(round(a, 2)); azel.append(round(b, 2))
        if k:
            s2 = rng.choice(pool, size=min(k, len(pool)), replace=False); azv.append(round(neto(entradas(int(x) for x in s2))[0], 2))
        else: azv.append(0.0)
    return {"dia": D, "red": R.red, "entradas": filas, "azar": az, "azar_limpios": azl, "azar_vuelven": azv, "azar_espejo": aze, "azar_espejo_limpios": azel, "azar_n": azn, "azar_n_limpios": aznl,
            "n_vuelven": k, "pool": int(len(pool))}

# ---------------------------------------------------------------- FASE rank
def fmt(x): return f"{x:,.0f}".replace(",", ".")

def leer_top(f, red):
    if not os.path.exists(f): return None
    L = [r for r in csv.DictReader(open(f), delimiter="\t") if r["red"] == red]
    return L or None

def rank():
    os.makedirs(OUT, exist_ok=True); os.makedirs(f"{AGG}/med_{VERSION}", exist_ok=True)
    solusd = sol_usd_serie(); clases = cargar_clases(); log("clases t150", len(clases)); avist = cargar_avist()
    hoy = os.environ.get("HOY") or dt.datetime.now(dt.UTC).strftime("%Y-%m-%d")
    for red in REDES:
        R = Red(red, solusd)
        if not R.dias: log(red, "sin resúmenes"); continue
        d = dt.date.fromisoformat(R.dias[0]) + dt.timedelta(days=MIN_DIAS); fin = dt.date.fromisoformat(hoy)
        tops = {}; nuevos = {}
        while d <= fin:
            D = d.isoformat(); d += dt.timedelta(days=1)
            f = f"{OUT}/top100_{D}.tsv"; ya = leer_top(f, red)
            sig = (dt.date.fromisoformat(D) + dt.timedelta(days=1)).isoformat()
            need_med = (not os.path.exists(f"{AGG}/med_{VERSION}/{red}_{D}.json")) and D in R.dias and sig in R.dias
            if ya and not need_med:
                tops[D] = [clave(red, r["billetera"]) for r in ya]; continue
            R.soltar((dt.date.fromisoformat(D) - dt.timedelta(days=VENT)).isoformat())
            rk = ranking(R, D)
            if rk is None: continue
            filas, eleg, st, granja_tok, topc = rk
            if ya: tops[D] = [clave(red, r["billetera"]) for r in ya]
            else:
                tops[D] = [x["wh"] for x in filas]; nuevos[D] = (filas, st); log(red, D, "top", len(filas), json.dumps(st))
            if need_med:
                prev = [tops[k] for k in sorted(tops) if k < D]
                antes = set(b for t in prev for b in t); ayer = set(prev[-1]) if prev else set()
                vuelven = {w for w in tops[D] if w in antes and w not in ayer}
                m = medir_dia(R, D, tops[D], eleg, vuelven, granja_tok, clases, avist, topc)
                if m:
                    m["stats"] = st; json.dump(m, open(f"{AGG}/med_{VERSION}/{red}_{D}.json", "w")); log(red, D, "medido entradas", len(m["entradas"]))
        dirs = direcciones(R, {x["wh"] for fl, _ in nuevos.values() for x in fl})
        for D, (filas, st) in nuevos.items():
            f = f"{OUT}/top100_{D}.tsv"
            viejas = [l.rstrip("\n").split("\t") for l in open(f)][1:] if os.path.exists(f) else []
            nv = [[red, str(i + 1), dirs.get(x["wh"], str(x["wh"])), f"{x['puntaje']:.2f}", str(x["tokens"]), f"{x['ganancia']:.2f}", f"{x['perdida']:.2f}",
                   str(x["operados"]), st["ventana"]] for i, x in enumerate(filas)]
            with open(f, "w") as fo:
                fo.write("red\tpuesto\tbilletera\tpuntaje\ttokens\tganancia\tperdida\ttokens_operados\tventana\n")
                for r in [x for x in viejas if x and x[0] != red] + nv: fo.write("\t".join(r) + "\n")
        R.P.clear(); R.ser.clear()
    historico(hoy); informe_medicion(); xlsx(hoy)

def tops_publicados():
    T = {}
    for f in sorted(glob.glob(f"{OUT}/top100_20*.tsv")):
        D = os.path.basename(f)[7:17]
        for r in csv.DictReader(open(f), delimiter="\t"): T.setdefault(D, {}).setdefault(r["red"], []).append(r)
    return T

def historico(hoy):
    T = tops_publicados(); dias = sorted(T); f = f"{OUT}/historico.tsv"
    viejo = {}
    if os.path.exists(f):
        for r in csv.DictReader(open(f), delimiter="\t"): viejo[(r["red"], r["billetera"])] = r
    H = {}
    for red in REDES:
        diasr = [d for d in dias if red in T[d]]
        pos = {d: {r["billetera"]: int(r["puesto"]) for r in T[d][red]} for d in diasr}
        punt = {d: {r["billetera"]: float(r["puntaje"]) for r in T[d][red]} for d in diasr}
        for b in {b for d in diasr for b in pos[d]}:
            en = [d for d in diasr if b in pos[d]]; pri = en[0]
            desde = [d for d in diasr if d >= pri]
            tramos = 0; prev = False; fuera = []
            for d in desde:
                x = b in pos[d]
                if x and not prev: tramos += 1
                if not x: fuera.append(d)
                prev = x
            ult = diasr[-1]
            H[(red, b)] = {"red": red, "billetera": b, "primera_entrada": pri, "ultima_vez_top": en[-1], "en_top_hoy": "si" if b in pos[ult] else "no",
                           "puesto_hoy": str(pos[ult].get(b, "")), "mejor_puesto": str(min(pos[d][b] for d in en)), "dias_en_top": str(len(en)),
                           "veces_entro": str(tramos), "veces_volvio": str(max(0, tramos - 1)), "dias_fuera": str(len(fuera)),
                           "puntaje_ultimo_top": f"{punt[en[-1]][b]:.2f}", "_fuera": fuera}
    compras_fuera(H)
    for k, r in viejo.items():
        if k not in H: H[k] = r; log("fila vieja conservada", k)
    cols = ["red", "billetera", "primera_entrada", "ultima_vez_top", "en_top_hoy", "puesto_hoy", "mejor_puesto", "dias_en_top", "veces_entro",
            "veces_volvio", "dias_fuera", "puntaje_ultimo_top", "fuera_tokens", "fuera_ganadores", "fuera_perdedores", "fuera_abiertos",
            "fuera_neto_usd", "fuera_ejemplos"]
    filas = sorted(H.values(), key=lambda r: (r["red"], r["primera_entrada"], r["billetera"]))
    if len(filas) < len(viejo): raise SystemExit("historico perdería filas: se aborta")
    with open(f, "w") as fo:
        fo.write("\t".join(cols) + "\n")
        for r in filas: fo.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")
    log("historico", len(filas), "filas (antes", len(viejo), ")")

def compras_fuera(H):
    """Para cada billetera del histórico: tokens que compró en días en que estaba FUERA del top (después de su 1.ª entrada) y su
    resultado realizado con todos los días siguientes grabados (ventas − costo proporcional; 'abierto' si vendió <50 % de lo comprado)."""
    solusd = {}
    if os.path.exists(f"{OUT}/sol_usd.tsv"):
        solusd = {r["dia"]: float(r["usd"]) for r in csv.DictReader(open(f"{OUT}/sol_usd.tsv"), delimiter="\t")}
    for red in REDES:
        fuente = "sol" if red == "solana" else "evm"; dias = dias_de(fuente)
        mias = {clave(red, k[1]): k for k in H if k[0] == red}
        if not mias: continue
        sel = np.fromiter(mias.keys(), dtype=np.int64)
        acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]); primera = {}; nombres = {}
        for d in dias:
            z = np.load(f"{AGG}/{fuente}/{d}/pares.npz"); wh = z["wh"]; ok = np.isin(wh, sel)
            if not ok.any(): continue
            u = solusd.get(d, 0) if red == "solana" else 1.0
            if red == "solana" and not u: u = solusd.get(max([k for k in solusd if k <= d], default=""), 0) or 0
            for w, m, v in zip(wh[ok], z["mh"][ok], z["q"][ok].astype(np.float64)):
                a = acc[(int(w), int(m))]; a[0] += v[0] * u; a[1] += v[1]; a[2] += v[2] * u; a[3] += v[3]
                if v[1] > 0 and (int(w), int(m)) not in primera: primera[(int(w), int(m))] = d
            for r in csv.DictReader(gzip.open(f"{AGG}/{fuente}/{d}/tokens.tsv.gz", "rt"), delimiter="\t"):
                if r["red"] == red: nombres[int(r["mh"])] = r["mint"]
        por = collections.defaultdict(list)
        for (w, m), d in primera.items(): por[w].append((d, m))
        for w, k in mias.items():
            fuera = set(H[k].get("_fuera") or [])
            L = [(d, m) for d, m in por.get(w, []) if d in fuera]
            g = p = ab = 0; neto = 0.0; ej = []
            for d, m in sorted(L):
                bq, bt, sq, st = acc[(w, m)]
                if bt > 0 and st < 0.5 * bt: ab += 1; ej.append(f"{nombres.get(m, m)}@{d}:abierto"); continue
                r = (sq - bq if st >= CIERRE_PCT * bt else sq * min(1.0, bt / st) - bq * min(1.0, st / bt)) if bt > 0 and st > 0 else -bq; neto += r
                if r > 0: g += 1
                else: p += 1
                ej.append(f"{nombres.get(m, m)}@{d}:{r:+.0f}")
            H[k].update(fuera_tokens=str(len(L)), fuera_ganadores=str(g), fuera_perdedores=str(p), fuera_abiertos=str(ab), fuera_neto_usd=f"{neto:.2f}",
                        fuera_ejemplos=" | ".join(ej[-5:]))

def informe_medicion():
    M = collections.defaultdict(list)
    for f in sorted(glob.glob(f"{AGG}/med_{VERSION}/*.json")):
        m = json.load(open(f)); M[m["red"]].append(m)
    L = ["MEDICIÓN TOP 100 vs AZAR (papel; top del día D armado solo con días anteriores; reglas en scripts/top100.py, fijadas 1-ene-2027)",
         f"Entrada {ENTRADA:.0f} USD, TP x{TP:g} / piso −{(1-PISO)*100:.0f} % / cierre {HORAS} h, costo {COSTO*100:.0f} %, rugs y sin datos −20, granja = no cobrable (aparte).",
         "Formato: n | ganancias / pérdidas | neto | sin top3 | mitades | % azar ≥  (medido = sobre datos grabados; supuesto = costo 4 % y latencia 5 s)",
         "Criterio de éxito (fijado 1-ene antes de medir las sombras): limpios y todas con neto > 0, sin top3 > 0, ambas mitades > 0 y azar ≥ ≤ 5 %;",
         "después confirmar en ≥7 días nuevos (no vistos). Si no se cumple NO se cierra: siguiente ajuste con fecha (regla PHVA R12).", ""]
    ent_all = []
    for red in REDES:
        ms = sorted(M.get(red, []), key=lambda m: m["dia"])
        if not ms: L.append(f"{red}: sin días medidos todavía"); continue
        E = [e for m in ms for e in m["entradas"]]; ent_all += E
        def linea(nombre, filtro, az=None, col=6, azn=None):
            xs = [e for e in E if filtro(e)]
            if not xs: return f"  {nombre}: n 0"
            r = [e[col] for e in xs]; g = sum(1 for x in r if x > 0); neto = sum(r); s3 = neto - sum(sorted(r)[-3:])
            dias = sorted({e[0] for e in xs}); mid = dias[len(dias) // 2] if dias else ""
            m1 = sum(e[col] for e in xs if e[0] < mid); m2 = sum(e[col] for e in xs if e[0] >= mid)
            paz = ""
            if az is not None and azn is not None:   # tamaños distintos: se compara el promedio por entrada
                tot = np.sum(np.array(az), axis=0) / np.maximum(np.sum(np.array(azn), axis=0), 1); pe = neto / len(xs)
                paz = f" | por entrada {pe:+.2f} | azar ≥ {100 * np.mean(tot >= pe):.1f} % (azar por entrada {float(np.mean(tot)):+.2f})"
            elif az is not None:
                tot = np.sum(np.array(az), axis=0); paz = f" | azar ≥ {100 * np.mean(tot >= neto):.1f} % (media azar {fmt(float(np.mean(tot)))})"
            return f"  {nombre}: n {len(xs)} | {g} / {len(xs) - g} | neto {fmt(neto)} | sin top3 {fmt(s3)} | mitades {fmt(m1)} / {fmt(m2)}{paz}"
        L.append(f"{red.upper()} ({ms[0]['dia']} .. {ms[-1]['dia']}, {len(ms)} días, medido)")
        T_ = lambda e: e[13] == "top" and e[10] == 1; C_ = lambda e: e[13] == "consistencia" and e[10] == 1
        L.append(" A) top 100, salida TP x2 / piso −50 % / 24 h (regla principal)")
        L.append(linea("contratos limpios", lambda e: T_(e) and e[8] == 1 and e[7] == 0, [m["azar_limpios"] for m in ms]))
        L.append(linea("todas (sin granja)", lambda e: T_(e) and e[7] == 0, [m["azar"] for m in ms]))
        L.append(linea("vuelven al top (sin granja)", lambda e: T_(e) and e[7] == 0 and e[9] == 1, [m["azar_vuelven"] for m in ms if m["n_vuelven"]]))
        L.append(linea("no vuelven (sin granja)", lambda e: T_(e) and e[7] == 0 and e[9] == 0))
        L.append(linea("granja: NO COBRABLE (no suma)", lambda e: T_(e) and e[7] == 1))
        if red != "solana":
            L.append(linea("REFERENCIA sin filtro de avistamiento (sesgo de supervivencia, NO usar)", lambda e: e[13] == "top" and e[10] == 0 and e[7] == 0))
        tipos = collections.Counter(e[5] for e in E if T_(e) and e[7] == 0); L.append("  salidas: " + ", ".join(f"{k} {v}" for k, v in tipos.most_common()))
        L.append(" B) SOMBRA PHVA: mismo top 100, salida ESPEJO (vende cuando la billetera vende; sin TP/piso; 24 h)")
        L.append(linea("contratos limpios", lambda e: T_(e) and e[8] == 1 and e[7] == 0, [m["azar_espejo_limpios"] for m in ms], 12))
        L.append(linea("todas (sin granja)", lambda e: T_(e) and e[7] == 0, [m["azar_espejo"] for m in ms], 12))
        L.append(" C) SOMBRA PHVA: top por CONSISTENCIA (≥10 tokens, ≥60 % ganadores), salida TP/piso  [azar = sorteos de A, por entrada]")
        L.append(linea("contratos limpios", lambda e: C_(e) and e[8] == 1 and e[7] == 0, [m["azar_limpios"] for m in ms], 6, [m["azar_n_limpios"] for m in ms]))
        L.append(linea("todas (sin granja)", lambda e: C_(e) and e[7] == 0, [m["azar"] for m in ms], 6, [m["azar_n"] for m in ms]))
        L.append(" D) SOMBRA PHVA: consistencia + salida espejo  [azar = sorteos de B, por entrada]")
        L.append(linea("contratos limpios", lambda e: C_(e) and e[8] == 1 and e[7] == 0, [m["azar_espejo_limpios"] for m in ms], 12, [m["azar_n_limpios"] for m in ms]))
        L.append(linea("todas (sin granja)", lambda e: C_(e) and e[7] == 0, [m["azar_espejo"] for m in ms], 12, [m["azar_n"] for m in ms]))
        L.append("")
    open(f"{OUT}/medicion.txt", "w").write("\n".join(L) + "\n"); print("\n".join(L))
    with open(f"{OUT}/medicion_entradas.tsv", "w") as fo:
        fo.write("dia\tred\ttoken\tbilletera_hash\tts_compra\tsalida\tresultado_usd\tgranja\tlimpio\tvuelve\tvisible\tsalida_espejo\tresultado_espejo_usd\tconjunto\n")
        for e in ent_all: fo.write("\t".join(str(x) for x in e) + "\n")

def xlsx(hoy):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError: log("sin openpyxl: no se genera xlsx"); return
    wb = Workbook(); ws = wb.active; ws.title = "top 100 de hoy"
    f = f"{OUT}/top100_{hoy}.tsv"
    if not os.path.exists(f):
        ult = sorted(glob.glob(f"{OUT}/top100_20*.tsv")); f = ult[-1] if ult else None
    for nombre, fuente in (("top 100 de hoy", f), ("todas las que han entrado", f"{OUT}/historico.tsv")):
        if nombre != "top 100 de hoy": ws = wb.create_sheet(nombre)
        if not fuente or not os.path.exists(fuente): continue
        for i, r in enumerate(csv.reader(open(fuente), delimiter="\t")):
            fila = []
            for x in r:
                try: fila.append(float(x) if i and ("." in x or x.lstrip("-").isdigit()) and not x.startswith("0x") and len(x) < 20 else x)
                except ValueError: fila.append(x)
            ws.append(fila)
        for c in ws[1]: c.font = Font(bold=True)
        ws.freeze_panes = "A2"
    wb.save(f"{OUT}/top100_billeteras.xlsx"); log("xlsx", f)

if __name__ == "__main__":
    if FASE == "agg":
        red = os.environ["RED"]; raw = os.environ["RAW"]
        for d in [x for x in os.environ.get("DIAS", "").split(",") if x]: agg_dia(red, raw, d)
    else: rank()
