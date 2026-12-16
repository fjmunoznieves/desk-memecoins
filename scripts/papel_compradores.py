"""PAPEL COMPRADORES (Fran OK 8-dic 15:51 UTC "dale procede con las pruebas"). Regla CONGELADA, cortes fijos (criterio tomado del perfil
siguen/caen de scripts/solana_compradores.py, 96 cruces; NO optimizados):
  token migrado a PumpSwap (trades del grabador, rama datos-solana-min) cruza 0,05 / 0,1 / 0,2M de MC (trade anterior debajo) y, con datos
  HASTA el cruce: % de SOL comprado por seriales (billeteras en >=20 tokens) < 10 %, compradores nuevos en los últimos 5 min > 100,
  trades por min (últimos 5) > 150.  Una entrada por token (el primer nivel que cumple).
Entrada: 1.er trade >= 60 s después del cruce (latencia). Salida: TP x1,5 / piso -25 en precios de trade (venta al 1.er trade que toca),
si no toca en 6 h: último trade. 20 USD, costos 2 %. Auditoría GT: precio de entrada vs rango (low..high) de la vela 1 min de GT del pool.
Cuenta oficial = solo migraciones DESPUÉS de CONGELADO. Lo anterior se muestra como referencia (dentro de muestra, sesgado).
Salida: datos/papel_compradores.tsv y datos/papel_compradores_resumen.txt"""
import gzip, json, subprocess, collections, time, os, urllib.request, numpy as np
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
    if g and g.get("data"):
        os.makedirs(os.path.dirname(SOLF), exist_ok=True); json.dump(g, open(SOLF, "w"))
SOLV = sorted(json.load(open(SOLF))["data"]["attributes"]["ohlcv_list"])
SOLT = np.array([x[0] for x in SOLV]); SOLP = np.array([x[4] for x in SOLV])
def solusd(t): return float(SOLP[max(0, min(len(SOLP) - 1, np.searchsorted(SOLT, t) - 1))])
subprocess.run(["git", "fetch", "-q", "origin", "datos-solana-min"], check=True)
archs = [l for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", "FETCH_HEAD"], capture_output=True, text=True).stdout.split()
         if l.startswith("solana_min/2026") and l.endswith(".jsonl.gz")]
TR = collections.defaultdict(list); CRE = {}; MIG = {}; POOL = {}; vistos = set()
for a in archs:
    raw = subprocess.run(["git", "show", f"FETCH_HEAD:{a}"], capture_output=True).stdout
    try: txt = gzip.decompress(raw).decode()
    except Exception: continue
    for l in txt.splitlines():
        try: d = json.loads(l)
        except Exception: continue
        ty = d.get("txType"); m = d.get("mint")
        if not m: continue
        sig = d.get("sig") or d.get("signature")
        if sig in vistos: continue
        vistos.add(sig)
        t = d.get("t") or d.get("ts")
        if ty == "create": CRE[m] = t; continue
        if ty == "migrate": MIG.setdefault(m, t); continue
        if ty in ("buy", "sell"):
            vs, vt = d.get("vSolInBondingCurve"), d.get("vTokensInBondingCurve")
            p = d.get("precio") or (vs / vt if vs and vt else None)
            TR[m].append((t, ty == "buy", d.get("trader") or d.get("traderPublicKey"), d.get("sol") or d.get("solAmount") or 0, p, 0))
        elif ty in ("ps_buy", "ps_sell"):
            TR[m].append((t, ty == "ps_buy", d.get("trader"), d.get("sol") or 0, d.get("precio"), 1))
            if d.get("pool"): POOL.setdefault(m, d["pool"])
# 15-dic arreglo de medición: un comprador es "serial" si YA había comprado >=20 tokens distintos ANTES del cruce
# (antes se contaban también tokens comprados después: la regla en vivo no puede ver el futuro y las filas cambiaban con cada corrida)
import bisect
PRIM = collections.defaultdict(list)
for m, L in TR.items():
    pb = {}
    for x in L:
        if x[1] and (x[2] not in pb or x[0] < pb[x[2]]): pb[x[2]] = x[0]
    for w, t1 in pb.items(): PRIM[w].append(t1)
for w in PRIM: PRIM[w].sort()
def nser(w, t): return bisect.bisect_right(PRIM.get(w, []), t)
# 16-dic: conteo de seriales para el evaluador EN VIVO del grabador (scripts/papel_vivo.py): tokens distintos por billetera hasta TS
# Se rehace cada 6 h (no cada hora: el archivo pesa ~3 MB y engordaría el repo); el evaluador suma lo posterior con sus 7 h de historia.
SERF = "datos/estudios/compradores/seriales_cuenta.json.gz"
try: _ts_prev = json.load(gzip.open(SERF, "rt"))["ts"]
except Exception: _ts_prev = 0
TS_ALL = max((x[0] for L in TR.values() for x in L if x[0]), default=0)
if TS_ALL - _ts_prev >= 6 * 3600:
    with gzip.open(SERF, "wt") as _f:
        json.dump({"ts": TS_ALL, "c": {w: len(v) for w, v in PRIM.items() if len(v) >= 10}}, _f)
ant = {}
if os.path.exists("datos/papel_compradores.tsv"):
    for l in open("datos/papel_compradores.tsv").read().splitlines()[1:]:
        c = l.split("\t"); ant[c[0]] = c
E = []; ahora = time.time()
for m, L in TR.items():
    if m not in MIG: continue
    L.sort(key=lambda x: x[0]); ps = [x for x in L if x[5] == 1 and x[4]]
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
    L = sorted(TR.get(m, []), key=lambda x: x[0]); ps = [x for x in L if x[5] == 1 and x[4]]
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
