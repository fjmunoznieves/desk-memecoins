"""PAPEL COMPRADORES (Fran OK 8-dic 15:51 UTC "dale procede con las pruebas"). Regla CONGELADA, cortes fijos (criterio tomado del perfil
siguen/caen de scripts/solana_compradores.py, 96 cruces; NO optimizados):
  token migrado a PumpSwap (trades del grabador, rama datos-solana-min) cruza 0,05 / 0,1 / 0,2M de MC (trade anterior debajo) y, con datos
  HASTA el cruce: % de SOL comprado por seriales (billeteras en >=20 tokens) < 10 %, compradores nuevos en los últimos 5 min > 100,
  trades por min (últimos 5) > 150.  Una entrada por token (el primer nivel que cumple).
Entrada: 1.er trade >= 60 s después del cruce (latencia). Salida: TP x1,5 / piso -25 en precios de trade (venta al 1.er trade que toca),
si no toca en 6 h: último trade. 20 USD, costos 2 %. Auditoría GT: precio de entrada vs rango (low..high) de la vela 1 min de GT del pool.
Cuenta oficial = solo migraciones DESPUÉS de CONGELADO. Lo anterior se muestra como referencia (dentro de muestra, sesgado).
Salida: datos/papel_compradores.tsv y datos/papel_compradores_resumen.txt"""
import gzip, io, json, subprocess, collections, time, os, urllib.request, numpy as np
CONGELADO = 1796745600  # 2026-12-08 16:00 UTC
NIV = [0.05, 0.1, 0.2]; SER_MAX, NUEVOS_MIN, TPM_MIN = 10, 100, 150
SOLF = "datos/estudios/compradores/sol_usd_hora.json"
def get(u):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk", "Accept": "application/json"}), timeout=30))
        except Exception:
            time.sleep(5 * (i + 1))
    return None
if not os.path.exists(SOLF) or time.time() - os.path.getmtime(SOLF) > 3 * 3600:
    g = get("https://api.geckoterminal.com/api/v2/networks/solana/pools/58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2/ohlcv/hour?aggregate=1&limit=1000")
    if g and g.get("data") and ((g["data"].get("attributes") or {}).get("ohlcv_list") or []):  # 20-dic: GT devolvió lista vacía y borró el precio SOL
        os.makedirs(os.path.dirname(SOLF), exist_ok=True); json.dump(g, open(SOLF, "w"))
SOLV = sorted(json.load(open(SOLF))["data"]["attributes"]["ohlcv_list"])
SOLT = np.array([x[0] for x in SOLV]); SOLP = np.array([x[4] for x in SOLV])
def solusd(t): return float(SOLP[max(0, min(len(SOLP) - 1, np.searchsorted(SOLT, t) - 1))])
subprocess.run(["git", "fetch", "-q", "origin", "datos-solana-min"], check=True)
archs = [l for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", "FETCH_HEAD"], capture_output=True, text=True).stdout.split()
         if l.startswith("solana_min/2026") and l.endswith(".jsonl.gz")]
# 20-dic arreglo de MEMORIA (sin cambio de regla): desde ~18-dic el proceso moría por falta de memoria (tuplas + set de firmas, ~36 M trades).
# Ahora columnas compactas (array) con ids enteros para mint/billetera y hash de firma; dedupe "primera aparición gana" igual que antes.
from array import array
import bisect
CRE = {}; MIG = {}; POOL = {}
MID = {}; MNAME = []; WID = {}; WNAME = []
def _mid(m):
    i = MID.get(m)
    if i is None: i = MID[m] = len(MNAME); MNAME.append(m)
    return i
def _wid(w):   # 25-dic MEMORIA: billetera = hash int64 (sin dict de textos); nombres solo para el archivo de seriales
    return hash(w)
A_H = array("q"); A_TY = array("b"); A_M = array("i"); A_T = array("d"); A_W = array("q"); A_S = array("d"); A_P = array("d"); A_PS = array("b")
POOLC = []  # (fila, mint, pool) candidatos; se aplica setdefault solo a filas que sobreviven al dedupe
TYC = {"create": 1, "migrate": 2, "buy": 3, "sell": 4, "ps_buy": 5, "ps_sell": 6}
nan = float("nan")
for a in archs:
    raw = subprocess.run(["git", "show", f"FETCH_HEAD:{a}"], capture_output=True).stdout
    try: txt = gzip.GzipFile(fileobj=io.BytesIO(raw))   # 25-dic MEMORIA: leer por líneas, sin descomprimir todo
    except Exception: continue
    try:
        for l in txt:
            try: d = json.loads(l)
            except Exception: continue
            m = d.get("mint")
            if not m: continue
            ty = TYC.get(d.get("txType"), 0)
            sig = d.get("sig") or d.get("signature")
            t = d.get("t") or d.get("ts")
            if ty in (3, 4):
                vs, vt = d.get("vSolInBondingCurve"), d.get("vTokensInBondingCurve")
                p = d.get("precio") or (vs / vt if vs and vt else None)
                w = d.get("trader") or d.get("traderPublicKey"); s = d.get("sol") or d.get("solAmount") or 0
            elif ty in (5, 6):
                p = d.get("precio"); w = d.get("trader"); s = d.get("sol") or 0
                if d.get("pool") and m not in POOL: POOL[m] = d["pool"]   # 25-dic MEMORIA 3: antes lista POOLC de decenas de millones de tuplas (~9 GB); un duplicado trae el mismo mint/pool, así que el primero gana igual
            else:
                p = None; w = None; s = 0
            A_H.append(hash(sig)); A_TY.append(ty); A_M.append(_mid(m)); A_T.append(t if t is not None else nan)
            A_W.append(_wid(w)); A_S.append(s); A_P.append(p if p else nan)
    except (OSError, EOFError): pass
    del txt, raw
H = np.frombuffer(A_H, dtype=np.int64); del A_H
_, keep = np.unique(H, return_index=True); del H
OK = np.zeros(len(A_TY), bool); OK[keep] = True; del keep
# 25-dic MEMORIA 2: filtrar columna por columna y soltar cada array original enseguida (antes había 2 copias completas a la vez)
TY = np.frombuffer(A_TY, dtype=np.int8)[OK]; del A_TY
MM = np.frombuffer(A_M, dtype=np.int32)[OK]; del A_M
TT = np.frombuffer(A_T, dtype=np.float64)[OK]; del A_T
WW = np.frombuffer(A_W, dtype=np.int64)[OK]; del A_W
SS = np.frombuffer(A_S, dtype=np.float64)[OK]; del A_S
PP = np.frombuffer(A_P, dtype=np.float64)[OK]; del A_P
_idx = np.flatnonzero(OK); del OK
for k in np.flatnonzero(TY == 1): CRE[MNAME[MM[k]]] = TT[k]
for k in np.flatnonzero(TY == 2): MIG.setdefault(MNAME[MM[k]], TT[k])
del _idx
TRD = TY >= 3
TY = TY[TRD]; MM = MM[TRD]; TT = TT[TRD]; WW = WW[TRD]; SS = SS[TRD]; PP = PP[TRD]; del TRD
_o = np.lexsort((TT, MM))  # estable: empates en t conservan el orden de archivo (igual que L.sort)
TY = TY[_o]; MM = MM[_o]; TT = TT[_o]; WW = WW[_o]; SS = SS[_o]; PP = PP[_o]; del _o
WHASH, WW = np.unique(WW, return_inverse=True); WW = WW.astype(np.int32)
NW = len(WHASH)
_ini = np.searchsorted(MM, np.arange(len(MNAME))); _fin = np.searchsorted(MM, np.arange(len(MNAME)), side="right")
def trades(m):
    i = MID.get(m)
    if i is None: return []
    a, b = _ini[i], _fin[i]
    return [(float(TT[k]), bool(TY[k] in (3, 5)), int(WW[k]), float(SS[k]), (None if PP[k] != PP[k] else float(PP[k])), int(TY[k] >= 5)) for k in range(a, b)]
# 15-dic: serial = ya había comprado >=20 tokens distintos ANTES del cruce. Primera compra por (mint, billetera), agrupada por billetera.
_b = np.flatnonzero((TY == 3) | (TY == 5))
_o = np.lexsort((TT[_b], WW[_b], MM[_b])); _b = _b[_o]
_bm, _bw, _bt = MM[_b], WW[_b], TT[_b]; del _b, _o
_pri = np.ones(len(_bm), bool); _pri[1:] = (_bm[1:] != _bm[:-1]) | (_bw[1:] != _bw[:-1])
_pw, _pt = _bw[_pri], _bt[_pri]; del _bm, _bw, _bt, _pri
_o = np.lexsort((_pt, _pw)); PW, PT = _pw[_o], _pt[_o]; del _o, _pw, _pt
_pi = np.searchsorted(PW, np.arange(NW)); _pf = np.searchsorted(PW, np.arange(NW), side="right")
def nser(w, t):
    i = w
    return int(np.searchsorted(PT[_pi[i]:_pf[i]], t, side="right"))
SERF = "datos/estudios/compradores/seriales_cuenta.json.gz"
try: _ts_prev = json.load(gzip.open(SERF, "rt"))["ts"]
except Exception: _ts_prev = 0
_tv = TT[(TT == TT) & (TT != 0)]
TS_ALL = float(_tv.max()) if len(_tv) else 0; del _tv
if TS_ALL - _ts_prev >= 6 * 3600:
    _n = _pf - _pi
    with gzip.open(SERF, "wt") as _f:
        _sel = {int(WHASH[i]): int(_n[i]) for i in np.flatnonzero(_n >= 10)}; _nom = {}
        for a in archs:   # 2.ª pasada solo para nombres de las billeteras seriales
            # 25-dic MEMORIA 2: esta 2.ª pasada (cada 6 h) descomprimía cada archivo entero + splitlines -> Killed a las 05 y 10 UTC
            raw = subprocess.run(["git", "show", f"FETCH_HEAD:{a}"], capture_output=True).stdout
            try:
                for l in gzip.GzipFile(fileobj=io.BytesIO(raw)):
                    try: d = json.loads(l)
                    except Exception: continue
                    w = d.get("trader") or d.get("traderPublicKey")
                    if w and hash(w) in _sel: _nom[w] = _sel[hash(w)]
            except (OSError, EOFError): pass
            del raw
        json.dump({"ts": TS_ALL, "c": _nom}, _f)
ant = {}
if os.path.exists("datos/papel_compradores.tsv"):
    for l in open("datos/papel_compradores.tsv").read().splitlines()[1:]:
        c = l.split("\t"); ant[c[0]] = c
E = []; ahora = time.time()
for m in MIG:
    L = trades(m); ps = [x for x in L if x[5] == 1 and x[4]]
    if len(ps) < 20: continue
    cur = [x for x in L if x[5] == 0 and x[4]]; p0 = ps[0][4]
    if cur and not (0.5 <= p0 / cur[-1][4] <= 2): continue
    if not cur and not (1e-7 <= p0 <= 2e-6): continue
    su = solusd(ps[0][0]); mc = np.array([x[4] * 1e9 * su / 1e6 for x in ps]); tt = np.array([x[0] for x in ps])
    for N in NIV:
        x = np.flatnonzero((mc[1:] >= N) & (mc[:-1] < N))
        if not len(x): continue
        k = x[0] + 1; tk = tt[k]
        H = [y for y in L if y[0] <= tk]; B = [y for y in H if y[1]]
        cw = collections.Counter()
        for y in B: cw[y[2]] += y[3]
        bsol = sum(cw.values())
        ser = sum(v for w, v in cw.items() if nser(w, tk) >= 20) / bsol * 100 if bsol else 100
        ult5 = [y for y in H if y[0] > tk - 300]; prev = {y[2] for y in H if y[0] <= tk - 300}
        nuevos = len({y[2] for y in ult5 if y[1]} - prev); tpm = len(ult5) / 5
        if not (ser < SER_MAX and nuevos > NUEVOS_MIN and tpm > TPM_MIN): continue
        ent = np.flatnonzero(tt >= tk + 60)
        if not len(ent): break
        je = ent[0]; e = mc[je]; r_ = mc[je:] / e; tr_ = tt[je:]
        h = np.flatnonzero(((r_ >= 1.5) | (r_ <= 0.75)) & (tr_ <= tt[je] + 6 * 3600))
        if len(h):
            res = (0.5 if r_[h[0]] >= 1.5 else r_[h[0]] - 1); est = "TP" if r_[h[0]] >= 1.5 else "piso"; ts_s = tr_[h[0]]
        elif ahora - tt[je] >= 6 * 3600 + 3600:
            w = np.flatnonzero(tr_ <= tt[je] + 6 * 3600)[-1]; res = r_[w] - 1; est = "6h"; ts_s = tr_[w]
        else:
            res = r_[-1] - 1; est = "abierta"; ts_s = tr_[-1]
        E.append(dict(tok=m, niv=N, tmig=MIG[m], tcruce=tk, tent=tt[je], mc_ent=e * 1e6, px_usd=ps[je][4] * su, ser=ser, nuevos=nuevos, tpm=tpm,
                      est=est, pct=res * 100, usd=20 * (res - 0.02) if est != "abierta" else np.nan, pool=POOL.get(m, ""), ofi=MIG[m] >= CONGELADO))
        break
# auditoría GT (solo filas cerradas sin auditar; se reusa lo ya auditado)
for e in E:
    c = ant.get(e["tok"]); e["gt"] = c[-1] if c and c[-1] not in ("", "sin_gt") else ""
    if e["gt"] or not e["pool"] or e["est"] == "abierta": continue
    t = int(e["tent"]); o = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{e['pool']}/ohlcv/minute?aggregate=1&before_timestamp={t + 120}&limit=10&currency=usd")
    time.sleep(2.2)
    try:
        v = [x for x in o["data"]["attributes"]["ohlcv_list"] if x[0] <= t < x[0] + 60]
        lo, hi = v[0][3], v[0][2]; p = e["px_usd"]
        e["gt"] = "ok" if lo * 0.9 <= p <= hi * 1.1 else f"fuera({p / ((lo + hi) / 2):.2f}x)"
    except Exception:
        e["gt"] = "sin_gt"
# 16-dic (Fran OK 13:12 UTC): PAPEL EN VIVO. Detecciones del grabador cada 5 min (rama datos-solana-min, papel_vivo/*.json).
# Entrada = 1.er trade de PumpSwap >= max(cruce + 60 s, detección): lo que de verdad se habría podido comprar. Misma salida y costos.
V = []
DETV = {}
for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", "FETCH_HEAD"], capture_output=True, text=True).stdout.split():
    if l.startswith("papel_vivo/") and l.endswith(".json"):
        try:
            for k, v in json.loads(subprocess.run(["git", "show", f"FETCH_HEAD:{l}"], capture_output=True).stdout).items(): DETV.setdefault(k, v)
        except Exception: pass
for m, d in DETV.items():
    L = trades(m); ps = [x for x in L if x[5] == 1 and x[4]]
    if not ps: V.append(dict(d, est="sin trades", pct=np.nan, usd=np.nan, tent=d["t_det"], px_usd=np.nan, mc_ent=np.nan, pool=POOL.get(m, ""))); continue
    su = solusd(ps[0][0]); mc = np.array([x[4] * 1e9 * su / 1e6 for x in ps]); tt = np.array([x[0] for x in ps])
    ent = np.flatnonzero(tt >= max(d["tcruce"] + 60, d["t_det"]))
    if not len(ent): V.append(dict(d, est="esperando", pct=np.nan, usd=np.nan, tent=d["t_det"], px_usd=np.nan, mc_ent=np.nan, pool=POOL.get(m, ""))); continue
    je = ent[0]; e = mc[je]; r_ = mc[je:] / e; tr_ = tt[je:]
    h = np.flatnonzero(((r_ >= 1.5) | (r_ <= 0.75)) & (tr_ <= tt[je] + 6 * 3600))
    if len(h): res = (0.5 if r_[h[0]] >= 1.5 else r_[h[0]] - 1); est = "TP" if r_[h[0]] >= 1.5 else "piso"
    elif ahora - tt[je] >= 6 * 3600 + 3600: w = np.flatnonzero(tr_ <= tt[je] + 6 * 3600)[-1]; res = r_[w] - 1; est = "6h"
    else: res = r_[-1] - 1; est = "abierta"
    V.append(dict(d, est=est, pct=res * 100, usd=20 * (res - 0.02) if est != "abierta" else np.nan, tent=tt[je], px_usd=ps[je][4] * su, mc_ent=e * 1e6, pool=POOL.get(m, "")))
antv = {}
if os.path.exists("datos/papel_vivo.tsv"):
    for l in open("datos/papel_vivo.tsv").read().splitlines()[1:]:
        c = l.split("\t"); antv[c[0]] = c
for e in V:
    c = antv.get(e["tok"]); e["gt"] = c[-1] if c and c[-1] not in ("", "sin_gt") else ""
    if e["gt"] or not e["pool"] or e["est"] not in ("TP", "piso", "6h"): continue
    t = int(e["tent"]); o = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{e['pool']}/ohlcv/minute?aggregate=1&before_timestamp={t + 120}&limit=10&currency=usd")
    time.sleep(2.2)
    try:
        v = [x for x in o["data"]["attributes"]["ohlcv_list"] if x[0] <= t < x[0] + 60]
        lo, hi = v[0][3], v[0][2]; p = e["px_usd"]
        e["gt"] = "ok" if lo * 0.9 <= p <= hi * 1.1 else f"fuera({p / ((lo + hi) / 2):.2f}x)"
    except Exception:
        e["gt"] = "sin_gt"
V.sort(key=lambda e: e["t_det"])
colsv = ["tok", "sym", "niv", "tcruce", "t_det", "atraso_min", "tent", "mc_ent", "ser", "nuevos", "tpm", "est", "pct", "usd", "pool", "gt"]
with open("datos/papel_vivo.tsv", "w") as f:
    f.write("\t".join(colsv) + "\n")
    for e in V:
        f.write("\t".join(str(round(e[c], 4)) if isinstance(e[c], float) else str(e[c]) for c in colsv) + "\n")
E.sort(key=lambda e: e["tent"])
cols = ["tok", "niv", "tmig", "tcruce", "tent", "mc_ent", "ser", "nuevos", "tpm", "est", "pct", "usd", "pool", "ofi", "gt"]
with open("datos/papel_compradores.tsv", "w") as f:
    f.write("\t".join(cols) + "\n")
    for e in E:
        f.write("\t".join(str(round(e[c], 4)) if isinstance(e[c], float) else str(e[c]) for c in cols) + "\n")
O = []
def q(z): O.append(z); print(z, flush=True)
def bloque(nom, L):
    C = [e for e in L if e["est"] != "abierta"]; g = [e["usd"] for e in C if e["usd"] > 0]; p = [e["usd"] for e in C if e["usd"] <= 0]
    s3 = sum(sorted([e["usd"] for e in C])[:-3]) if len(C) > 3 else 0
    aud = sum(1 for e in C if e["gt"] == "ok")
    q(f"{nom}: n {len(L)} (cerradas {len(C)}, abiertas {len(L) - len(C)}) | ganan {len(g)} +{sum(g):.1f} / pierden {len(p)} {sum(p):.1f} | neto {sum(g) + sum(p):+.1f} | sin top3 {s3:+.1f} | GT ok {aud}/{len(C)}")
    if len(C) >= 4:
        mid = len(C) // 2; q(f"   mitades {sum(e['usd'] for e in C[:mid]):+.1f} / {sum(e['usd'] for e in C[mid:]):+.1f}")
q(f"PAPEL COMPRADORES | actualizado {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC | congelado {time.strftime('%Y-%m-%d %H:%M', time.gmtime(CONGELADO))} UTC")
q(f"Regla: cruce 0,05/0,1/0,2M en PumpSwap, seriales <{SER_MAX} %, nuevos 5 min >{NUEVOS_MIN}, trades/min >{TPM_MIN}; +60 s; TP x1,5 / piso -25 / 6 h; 2 %; 20 USD")
bloque("OFICIAL desde congelado", [e for e in E if e["ofi"]])
bloque("Referencia antes de congelar (dentro de muestra)", [e for e in E if not e["ofi"]])
q("")
VC = [e for e in V if e["est"] in ("TP", "piso", "6h", "abierta")]
bloque("EN VIVO cada 5 min (desde 16-dic; entrada = 1.er trade desde max(cruce+60 s, detección))", VC)
if V:
    q(f"   detecciones {len(V)} | atraso mediano {np.median([e['atraso_min'] for e in V]):.1f} min | sin trades/esperando {sum(e['est'] in ('sin trades', 'esperando') for e in V)}")
    of = {e["tok"] for e in E if e["ofi"] and e["tent"] >= min(e2["t_det"] for e2 in V) - 3600}; vi = {e["tok"] for e in V}
    q(f"   comparación con el cálculo horario (mismo periodo): ambos {len(of & vi)} | solo horario {len(of - vi)} | solo en vivo {len(vi - of)}")
    for e in V[-10:]:
        q(f"   {time.strftime('%m-%d %H:%M', time.gmtime(e['t_det']))} {e['sym'] or '?'} {e['tok']} {e['niv']}M atraso {e['atraso_min']} min {e['est']} "
          + (f"{e['pct']:+.0f} %" if e['pct'] == e['pct'] else "") + f" GT {e['gt'] or '-'} https://dexscreener.com/solana/{e['tok']}")
q("")
for e in [e for e in E if e["ofi"]][-10:]:
    q(f"   {time.strftime('%m-%d %H:%M', time.gmtime(e['tent']))} {e['tok']} {e['niv']}M MC {e['mc_ent'] / 1e3:.0f}k {e['est']} {e['pct']:+.0f} % GT {e['gt'] or '-'} https://dexscreener.com/solana/{e['tok']}")
open("datos/papel_compradores_resumen.txt", "w").write("\n".join(O) + "\n")
