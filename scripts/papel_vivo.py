"""PAPEL COMPRADORES EN VIVO (Fran OK 16-dic 13:12 UTC: "si evalua cada 5 minutos ... soportado en eso, para ver como se comporta").
Paper, solo registra. La REGLA es la misma congelada de scripts/papel_compradores.py (8-dic 16:00 UTC), sin cambios:
  token migrado a PumpSwap cruza 0,05 / 0,1 / 0,2M de MC y, con datos HASTA el cruce: % de SOL comprado por seriales (>=20 tokens
  distintos ANTES del cruce) < 10 %, compradores nuevos últimos 5 min > 100, trades/min (últimos 5) > 150. Una entrada por token.
Diferencia: corre DENTRO del grabador Solana cada 5 min con los trades que el grabador ve en vivo + las últimas horas de la rama
datos-solana-min (curva de tokens nacidos en turnos anteriores). La detección guarda t_det; la entrada en papel se toma al
1.er trade >= max(cruce + 60 s, t_det) (lo que de verdad se habría podido comprar) y la mide scripts/papel_compradores.py cada hora.
Seriales: conteo por billetera hasta el último dato de la corrida horaria (datos/estudios/compradores/seriales_cuenta.json.gz) + tokens
nuevos comprados después en los datos cargados/en vivo."""
import gzip, json, time, os, collections, bisect, calendar, urllib.request, numpy as np
NIV = [0.05, 0.1, 0.2]; SER_MAX, NUEVOS_MIN, TPM_MIN = 10, 100, 150
CADA = 300; VIVO_MAX = 15 * 60; HORAS_HIST = float(os.environ.get("PAPEL_VIVO_HORAS", 7))
REPO = os.environ.get("GITHUB_REPOSITORY", ""); GTOKEN = os.environ.get("GITHUB_TOKEN", ""); TURNO = os.environ.get("TURNO", "x")
TR = collections.defaultdict(list); SIGS = set(); MIG = {}; SYM = {}; NACE = {}
FB = collections.defaultdict(dict)   # billetera -> {mint: 1.ª compra} en lo cargado/en vivo; cuentan solo las posteriores al conteo horario
SNAP = {"ts": 0, "c": {}}; DET = {}; DET_TARDE = set(); n = collections.Counter()
GANCHO = None   # 1-ene: función opcional que recibe cada línea de la historia (reeval_solana.gancho_historia)
SOLV = None; CARGADOS = set()   # sha de archivos de la rama ya cargados (16-dic: recarga en cada ciclo)
def _api(metodo, ruta, cuerpo=None, raw=False):
    q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{ruta}", data=json.dumps(cuerpo).encode() if cuerpo else None, method=metodo,
                               headers={"Authorization": f"Bearer {GTOKEN}", "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
                                        "User-Agent": "desk-papel-vivo"})
    r = urllib.request.urlopen(q, timeout=120).read()
    return r if raw else json.loads(r)
def agregar(d, solo_mig=False):
    """Un evento del grabador (mismo formato que los .jsonl.gz). Deduplica por firma. solo_mig: historia, guarda trades solo de migrados."""
    ty = d.get("txType"); m = d.get("mint")
    if not m: return
    if ty == "create":
        if d.get("symbol"): SYM[m] = d.get("symbol")
        return
    if ty == "migrate": MIG.setdefault(m, d.get("t") or d.get("ts")); return
    sig = d.get("sig") or d.get("signature")
    if ty in ("buy", "sell", "ps_buy", "ps_sell"):
        if sig:
            if sig in SIGS: return
            SIGS.add(sig)
        t = d.get("t") or d.get("ts")
        w = d.get("trader") or d.get("traderPublicKey")
        if ty in ("buy", "ps_buy") and w and t and (m not in FB[w] or t < FB[w][m]): FB[w][m] = t
        if solo_mig and m not in MIG: return
        NACE.setdefault(m, t)
        if ty in ("buy", "sell"):
            vs, vt = d.get("vSolInBondingCurve"), d.get("vTokensInBondingCurve")
            p = d.get("precio") or (vs / vt if vs and vt else None)
            TR[m].append((t, ty == "buy", d.get("trader") or d.get("traderPublicKey"), d.get("sol") or d.get("solAmount") or 0, p, 0))
        else:
            TR[m].append((t, ty == "ps_buy", d.get("trader"), d.get("sol") or 0, d.get("precio"), 1))
def cargar_historia(inicial=True):
    """Archivos de las últimas HORAS_HIST horas de la rama datos-solana-min + conteo de seriales + detecciones ya hechas.
    16-dic (hueco BR8R…pump: migró 13:44 en el turno anterior, cruzó 13:57 y el archivo del turno anterior se subió 14:09, después de
    la carga inicial): con inicial=False se llama en cada ciclo y solo baja archivos nuevos o cambiados (por sha)."""
    global SNAP, SOLV
    if not inicial: return _cargar_rama(False)
    try: SNAP = json.load(gzip.open("datos/estudios/compradores/seriales_cuenta.json.gz", "rt")); n["seriales_snap"] = len(SNAP["c"])
    except Exception as e: n["seriales_snap_error " + type(e).__name__] += 1
    try: SOLV = sorted(json.load(open("datos/estudios/compradores/sol_usd_hora.json"))["data"]["attributes"]["ohlcv_list"])
    except Exception as e: n["sol_usd_error"] += 1
    _cargar_rama(True)
def _cargar_rama(inicial):
    if not (REPO and GTOKEN): return
    BRUTO = []; ahora = time.time(); dias = sorted({time.strftime("%Y-%m-%d", time.gmtime(ahora - h * 3600)) for h in range(int(HORAS_HIST) + 2)})
    for dia in dias:
        try: lista = _api("GET", f"contents/solana_min/{dia}?ref=datos-solana-min")
        except Exception: continue
        for it in lista:
            try: hh = int(it["name"][:2])
            except Exception: continue
            t_arch = calendar.timegm(time.strptime(f"{dia} {hh}", "%Y-%m-%d %H"))
            if ahora - t_arch > HORAS_HIST * 3600 + 3600 or it.get("sha") in CARGADOS: continue
            try:
                BRUTO.append(gzip.decompress(_api("GET", f"contents/solana_min/{dia}/{it['name']}?ref=datos-solana-min", raw=True)).decode())
                CARGADOS.add(it.get("sha")); n["hist_archivos" if inicial else "hist_archivos_nuevos"] += 1
            except Exception as e: n["hist_error " + type(e).__name__] += 1
    for txt in BRUTO:   # 1.ª pasada: migraciones y símbolos (para guardar solo trades de migrados)
        for l in txt.splitlines():
            if '"migrate"' in l or '"create"' in l:
                try:
                    d = json.loads(l); agregar(d)
                    if GANCHO: GANCHO(d)
                except Exception: pass
    for txt in BRUTO:
        for l in txt.splitlines():
            if '"migrate"' in l or '"create"' in l: continue
            try:
                d = json.loads(l); agregar(d, solo_mig=True)
                if GANCHO: GANCHO(d)   # 1-ene: reeval_solana.py toma creador y snipers de tokens nacidos en turnos anteriores (no cambia la regla)
            except Exception: pass
    BRUTO.clear(); n["hist_tokens_migrados"] = len(MIG)
    try:
        for it in _api("GET", "contents/papel_vivo?ref=datos-solana-min"):
            if it.get("sha") in CARGADOS: continue
            try:
                CARGADOS.add(it.get("sha"))
                for k, v in json.loads(_api("GET", f"contents/papel_vivo/{it['name']}?ref=datos-solana-min", raw=True)).items(): DET.setdefault(k, v)
            except Exception: pass
    except Exception: pass
    n["det_previas"] = len(DET)
def solusd(t):
    if not SOLV: return 130.0
    T = [x[0] for x in SOLV]; return float(SOLV[max(0, min(len(SOLV) - 1, bisect.bisect_left(T, t) - 1))][4])
def evaluar():
    """Misma lógica de papel_compradores.py; solo registra cruces nuevos (no detectados antes)."""
    ahora = time.time(); ts_snap = SNAP.get("ts", 0); cnt = SNAP.get("c", {})
    # seriales: tokens que cada billetera compró por primera vez DESPUÉS del conteo horario (sin haberlos comprado antes en lo cargado)
    PRIM = {w: sorted(t for t in list(v.values()) if t > ts_snap) for w, v in list(FB.items())}   # list(): el grabador agrega en paralelo (RuntimeError h15)
    for m in [m for m in list(TR) if m not in MIG and ahora - NACE.get(m, ahora) > 3 * 3600]: TR.pop(m, None)   # poda: no migró en 3 h
    if len(SIGS) > 3_000_000: SIGS.clear()
    def nser(w, t): return cnt.get(w, 0) + bisect.bisect_right(PRIM.get(w, []), t)
    nuevas = []
    for m, L in list(TR.items()):
        if m not in MIG or m in DET or m in DET_TARDE: continue
        L = sorted(list(L), key=lambda x: x[0]); ps = [x for x in L if x[5] == 1 and x[4]]
        if len(ps) < 20: continue
        cur = [x for x in L if x[5] == 0 and x[4]]; p0 = ps[0][4]
        if cur and not (0.5 <= p0 / cur[-1][4] <= 2): continue
        if not cur and not (1e-7 <= p0 <= 2e-6): continue
        su = solusd(ps[0][0]); mc = np.array([x[4] * 1e9 * su / 1e6 for x in ps]); tt = np.array([x[0] for x in ps])
        for N in NIV:
            x = np.flatnonzero((mc[1:] >= N) & (mc[:-1] < N))
            if not len(x): continue
            k = x[0] + 1; tk = float(tt[k])
            H = [y for y in L if y[0] <= tk]; B = [y for y in H if y[1]]
            cw = collections.Counter()
            for y in B: cw[y[2]] += y[3]
            bsol = sum(cw.values())
            ser = sum(v for w, v in cw.items() if nser(w, tk) >= 20) / bsol * 100 if bsol else 100
            ult5 = [y for y in H if y[0] > tk - 300]; prev = {y[2] for y in H if y[0] <= tk - 300}
            nuevos = len({y[2] for y in ult5 if y[1]} - prev); tpm = len(ult5) / 5
            if not (ser < SER_MAX and nuevos > NUEVOS_MIN and tpm > TPM_MIN): continue
            if ahora - tk > VIVO_MAX:   # cruce viejo (historia cargada): no es "en vivo"; se marca para no reevaluarlo
                DET_TARDE.add(m); n["cruces_viejos_ignorados"] += 1; break
            DET[m] = dict(tok=m, sym=SYM.get(m, ""), niv=N, tmig=MIG[m], tcruce=tk, t_det=round(ahora, 1), atraso_min=round((ahora - tk) / 60, 1),
                          mc_cruce=round(float(mc[k]) * 1e6), ser=round(ser, 2), nuevos=nuevos, tpm=round(tpm, 1), turno=TURNO)
            nuevas.append(DET[m]); break
    n["evaluaciones"] += 1; n["detecciones"] += len(nuevas)
    return nuevas
def subir(nuevas):
    if not (REPO and GTOKEN) or not nuevas: return
    import base64
    ruta = f"contents/papel_vivo/{TURNO}.json"; propias = {k: v for k, v in DET.items() if v.get("turno") == TURNO}
    cuerpo = {"message": f"papel vivo turno {TURNO}", "branch": "datos-solana-min", "content": base64.b64encode(json.dumps(propias).encode()).decode()}
    try:
        try: cuerpo["sha"] = _api("GET", f"{ruta}?ref=datos-solana-min")["sha"]
        except Exception: pass
        _api("PUT", ruta, cuerpo); n["det_subidas"] += 1
    except Exception as e: n["det_subir_error " + type(e).__name__] += 1
    for d in nuevas:
        texto = (f"**[PAPEL COMPRADORES EN VIVO]** {d['sym'] or '?'} | solana | `{d['tok']}`\n"
                 f"Cruce {d['niv']}M a las {time.strftime('%H:%M:%S', time.gmtime(d['tcruce']))} UTC, detectado {time.strftime('%H:%M:%S', time.gmtime(d['t_det']))} "
                 f"(atraso {d['atraso_min']} min) | seriales {d['ser']} % | nuevos 5 min {d['nuevos']} | trades/min {d['tpm']}\n"
                 f"Entrada en papel: 1.er trade desde max(cruce + 60 s, detección). Salida TP x1,5 / piso -25 % / 6 h. Paper, no se opera.\n"
                 f"https://dexscreener.com/solana/{d['tok']}")
        try: _api("POST", "issues/526/comments", {"body": texto}); n["avisos"] += 1
        except Exception as e: n["aviso_error " + type(e).__name__] += 1
