"""FRENTE W en vivo (paper). Fran OK 3-dic 15:26 UTC ("vamos a tener que analizar esto en medición real"). Solo registra y mide:
no compra, no toca billeteras. Regla congelada hasta la decisión del 20-dic (datos/frente_w_modelo.json, no se reentrena).

1) REGISTRAR: cada token visto por PRIMERA vez en datos/universo_escaneos.tsv desde el arranque, de la población del estudio
   (edad <= 6 h, MC <= 4,4M, liq >= 15k como la sombra, liq/MC <= 138 % = descarte de rugs; Solana/BSC/Robinhood) se puntúa con
   las variables de ese momento (perfil, holders, hipótesis h*, temperatura pump.fun). Puntaje >= corte (0,320) = señal.
2) MEDIR: pasadas 24 h de la señal, velas GT 1 min; entrada = cierre del primer minuto desde que lo vimos (como el estudio);
   salida TP x2 o piso -35 % al llenado realista (peor entre cierre y apertura siguiente); limpieza de velas absurdas; x200 = dato raro.
3) REPORTE: datos/frente_w_resumen.txt con las dos carteras que pidió Fran (5 fijas de 20 USD; reinvirtiendo 1/5 del capital),
   acierto, sin top3, por cadena y lista con contrato y DexScreener. Criterio 20-dic: >= 30 entradas, acierto >= 33 %, + sin top3."""
import csv, json, gzip, os, time, math, glob, collections, statistics as st, datetime as dt, urllib.request, urllib.error
ARRANQUE = int(os.environ.get("FRENTE_DESDE", 1796314200))   # 2026-12-03 16:10 UTC: solo tokens vistos por primera vez desde aquí
M = json.load(open("datos/frente_w_modelo.json"))
PRE = os.environ.get("FRENTE_PREFIJO", "datos/frente_w")   # para pruebas: otro prefijo, no toca los archivos reales
SEN = PRE + ".tsv"; EVA = PRE + "_evaluados.tsv"; RES = PRE + "_resumen.txt"
CAMPOS = ["ts", "hora_utc", "cadena", "token", "sym", "mc", "liq", "edad_h", "puntaje", "estado", "pool", "t_entrada", "p_entrada",
          "salida", "mult", "usd20", "motivo", "pico24", "medido_utc", "mult_b", "usd20_b", "motivo_b", "t_salida_b", "mult_c", "usd20_c", "motivo_c", "t_salida_c"]
# Fran 3-dic 20:06 UTC (OK): salida SOMBRA solo para BSC, medida en paralelo sin cambiar la regla congelada:
# mitad en x2 y el resto con trail 30 % desde el máximo de cierre (estudio scripts/salidas_W.py). Se compara el 20-dic.
# Fran 9-dic 09:11 UTC ("realiza a como prueba w 3"): esta salida pasa a PRUEBA W-3 en paper (solo BSC), con su propio renglón,
# avisos y cartera 20 fijo; la regla W congelada no cambia. Cuenta desde W3_DESDE; lo anterior se muestra como referencia rellenada.
W3_DESDE = 1796807700   # 2026-12-09 09:15 UTC
# Fran 9-dic 10:10 UTC (tarjeta "Sí, prueba aparte (W-4 RH)"): Robinhood con TP x2 / piso -50 % (todo de una vez), medido aparte.
W4_DESDE = int(os.environ.get("W4_DESDE", 1796811300))   # 2026-12-09 10:15 UTC
def salida_c(post, p):
    for j in range(1, len(post)):
        c = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else c
        if c >= 2 * p or c < 0.5 * p: return min(c, nx) / p, ("TP x2" if c >= 2 * p else "piso -50 %"), post[j][0]
    return post[-1][4] / p, "fin 24 h", post[-1][0]
def salida_b(post, p, trail=0.30):
    rest, acum, mx, armado = 1.0, 0.0, p, False
    for j in range(1, len(post)):
        c = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else c; fill = min(c, nx) / p; mx = max(mx, c)
        if not armado and c < 0.65 * p: return acum + rest * fill, "piso -35 %", post[j][0]
        if not armado and c >= 2 * p: acum += 0.5 * fill; rest = 0.5; armado = True; continue
        if armado and c < mx * (1 - trail): return acum + rest * fill, f"mitad x2 + trail 30 % (máx x{mx / p:.2f})", post[j][0]
    return acum + rest * post[-1][4] / p, ("mitad x2 + fin 24 h" if armado else "fin 24 h"), post[-1][0]
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
def leer(f): return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
def escribir(f, filas, campos):
    with open(f, "w", newline="") as h:
        w = csv.DictWriter(h, campos, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(filas)
pf = {}
try: pf = {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in json.load(open("datos/estudios/temperatura/pumpfun_vol.json"))["totalDataChart"]}
except Exception: pass
def temp(d):
    y = d - dt.timedelta(days=1); prev = [pf[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in pf]
    return pf[y] / st.median(prev) if y in pf and len(prev) >= 20 else None
HIP = collections.defaultdict(list)
for f in glob.glob("datos/h*_sombra.tsv"):
    h = os.path.basename(f).replace("_sombra.tsv", "")
    if h not in ("h25", "h27", "h30", "h31s", "h33", "h34", "h34rt"): continue
    for r in leer(f):
        try: HIP[r["token"]].append(int(float(r["ts"])))
        except (ValueError, KeyError, TypeError): pass
def puntaje(x):
    z = M["intercepto"]
    for k, med, mu, sd, c in zip(M["keys"], M["mediana"], M["media"], M["escala"], M["coef"]):
        v = x.get(k); v = med if v is None or (isinstance(v, float) and math.isnan(v)) else v
        z += (v - mu) / sd * c
    return 1 / (1 + math.exp(-z))
# ---------- 1) registrar ----------
# 3-dic (Fran: escanear cada hora): el escaneo ligero escribe en universo_ligero.tsv para no cambiar lo que leen las hipótesis
U = [r for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv") for r in leer(f) if (r.get("ts") or "").isdigit()]
primera = {}
for r in sorted(U, key=lambda r: int(r["ts"])):
    if r["token"]: primera.setdefault(r["token"], r)
sen = leer(SEN); ya = {r["token"] for r in sen}
eva = leer(EVA); ya_eva = {r["token"] for r in eva}
nuevas = 0; AVISOS = []   # Fran 3-dic 16:01: avisar cada entrada y salida (issue de GitHub)
for tok, r in primera.items():
    ts = int(r["ts"])
    if ts < ARRANQUE or tok in ya_eva or r["cadena"] not in ("solana", "bsc", "robinhood"): continue
    mc, liq, edad = num(r["mc"]), num(r["liq"]), num(r["edad_h"])
    liq_mc = liq / mc * 100 if liq and mc else None
    pobl = bool(mc and mc <= 4.4e6 and edad is not None and edad <= 6 and liq and liq >= 15000 and (liq_mc is None or liq_mc <= 138))
    c1 = num(r["c1"])
    if c1 is not None and c1 > 1e5: pobl = False
    # misma fila que el estudio: la última del token con ts <= verlo + 120 s
    filas = [q for q in U if q["token"] == tok and int(q["ts"]) <= ts + 120] if pobl else []
    q = filas[-1] if filas else r
    hs = [t for t in HIP.get(tok, []) if t <= ts + 120]
    v5 = num(q["v5"])
    x = dict(mc=mc, liq_mc=liq_mc, c1=num(q["c1"]), c5=num(q["c5"]), v5mc=(v5 / mc * 100 if v5 is not None and mc else None), bs5=num(q["bs"]),
             sol=1 if r["cadena"] == "solana" else 0, bsc=1 if r["cadena"] == "bsc" else 0, edad=edad, holders=num(q.get("holders")),
             hchg1h=num(q.get("hold_chg1h")), hchg5m=num(q.get("hold_chg5m")), netos1h=num(q.get("netos1h")), org1h=num(q.get("organicos1h")),
             traders1h=num(q.get("traders1h")), oscore=num(q.get("organic_score")), top=num(q.get("top_holders")),
             temp=temp(dt.datetime.fromtimestamp(ts, dt.UTC).date()), hip=len(hs), hip_reciente=1 if hs and ts + 120 - max(hs) < 6 * 3600 else 0,
             ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0)
    s = puntaje(x) if pobl else None
    eva.append(dict(ts=ts, token=tok, cadena=r["cadena"], sym=r["sym"], mc=r["mc"], poblacion=int(pobl), puntaje=("" if s is None else f"{s:.4f}"),
                    senal=int(bool(s is not None and s >= M["corte"]))))
    if s is not None and s >= M["corte"] and tok not in ya:
        sen.append(dict(ts=ts, hora_utc=r["hora_utc"], cadena=r["cadena"], token=tok, sym=r["sym"], mc=r["mc"], liq=r["liq"], edad_h=r["edad_h"],
                        puntaje=f"{s:.4f}", estado="pendiente")); ya.add(tok); nuevas += 1
        AVISOS.append(f"ENTRADA (papel){' [W-2]' if 'w2' in (r.get('fuente') or '') else ''} {r['hora_utc']} UTC | {r['sym']} | {r['cadena']} | `{tok}` | MC {float(r['mc'])/1e3:.0f}k | puntaje {s:.2f} | "
                      f"TP x2 / piso -35 % | se mide a las 24 h | https://dexscreener.com/{r['cadena']}/{tok}")
escribir(EVA, eva, ["ts", "token", "cadena", "sym", "mc", "poblacion", "puntaje", "senal"])
# 10-dic 22:00 UTC: la medición se pasaba del tope del job (30 min) desde 18:56 UTC y la señal nueva quedaba sin escribir;
# ahora las señales nuevas se guardan ANTES de medir y la medición tiene presupuesto (lo que no alcance se mide la hora siguiente).
escribir(SEN, sen, CAMPOS)
if AVISOS: open(PRE + "_avisos.md", "w").write("\n".join(f"- {a}" for a in AVISOS) + "\n")
PRESUPUESTO = float(os.environ.get("FRENTE_PRESUPUESTO_MEDIR", 540)); t_ini = time.time()
# ---------- 2) medir ----------
def get(u, tries=5):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(4)
    return None
def limpiar(v):
    lim = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        lim.append(c)
    return lim
ahora = time.time(); medidas = 0
for r in sorted(sen, key=lambda r: (r["estado"] != "pendiente", int(r["ts"]))):   # pendientes primero, luego reintentos "sin datos"
    if r["estado"] not in ("pendiente", "sin datos") or ahora < int(r["ts"]) + 86400 + 600: continue
    if time.time() - t_ini > PRESUPUESTO: print("presupuesto de medición agotado; sigue la hora siguiente"); break
    ts = int(r["ts"]); pool = r.get("pool")
    if not pool:
        d = get(f"https://api.dexscreener.com/tokens/v1/{r['cadena']}/{r['token']}") or []
        best = max(d, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0) if d else None
        if best: pool = best["pairAddress"]
        else:
            g = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/tokens/{r['token']}/pools?page=1"); time.sleep(2.1)
            if g and g.get("data"): pool = (g["data"][0].get("attributes") or {}).get("address")
    # 9-dic (Fran OK 15:17 UTC, caso 1000POE): si la 1.ª vela del pool llega > 10 min después de la señal (pool nacido después),
    # se prueba con los otros pools del token que ya existían al momento de la señal (GT, mayor reserva primero);
    # si ninguno tiene precio dentro de 10 min, la señal queda "sin datos" (no se mide con un precio que no existía).
    def velas(pool):
        v = []; fallo = False
        for bt in (ts + 1000 * 60, ts + 1450 * 60):
            d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={bt}")
            if d: v += d["data"]["attributes"]["ohlcv_list"]
            else: fallo = True
            time.sleep(2.1)
        return v, fallo
    v, fallo = velas(pool) if pool else ([], False)
    # 4-dic: si una llamada a GT falla, la otra puede traer velas que empiezan tarde (抄底: 1.ª vela 49 min después) -> no medir, reintentar la hora siguiente
    if fallo and v: continue
    v = limpiar(sorted({tuple(c) for c in v if ts - 600 <= c[0] <= ts + 86400}))
    c0 = [c for c in v if c[0] >= ts]
    if not c0 or c0[0][0] > ts + 600:
        g = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/tokens/{r['token']}/pools?page=1"); time.sleep(2.1)
        otros = sorted([(float((p.get("attributes") or {}).get("reserve_in_usd") or 0), (p.get("attributes") or {}).get("address")) for p in ((g or {}).get("data") or [])
                        if (p.get("attributes") or {}).get("address") != pool and dt.datetime.fromisoformat((p["attributes"].get("pool_created_at") or "2100-01-01T00:00:00Z").replace("Z", "+00:00")).timestamp() <= ts + 600], reverse=True)
        c0 = []
        for _, alt in otros[:3]:
            v2, f2 = velas(alt)
            v2 = limpiar(sorted({tuple(c) for c in v2 if ts - 600 <= c[0] <= ts + 86400})); c2 = [c for c in v2 if c[0] >= ts]
            if c2 and c2[0][0] <= ts + 600 and not (f2 and v2): pool, c0 = alt, c2; break
        if not c0: c0 = [[ts + 10 ** 9, 0, 0, 0, 0, 0]]   # fuerza "sin datos" abajo (ningún pool con precio a tiempo)
    r["pool"] = pool or ""; r["medido_utc"] = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M")
    if len(c0) < 3 or not c0[0][4]:
        r["estado"] = "sin datos" if ahora < ts + 3 * 86400 else "sin datos final"; continue
    p = c0[0][4]; post = c0
    pico = max(c[4] for c in post[1:]) / p
    if pico > 200: r["estado"] = "dato raro x200"; continue
    mult, motivo, t_out = post[-1][4] / p, "fin 24 h", post[-1][0]
    for j in range(1, len(post)):
        c = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else c
        if c >= 2 * p or c < 0.65 * p:
            mult, motivo, t_out = min(c, nx) / p, ("TP x2" if c >= 2 * p else "piso -35 %"), post[j][0]; break
    r.update(estado="medido", t_entrada=post[0][0] + 60, p_entrada=f"{p:.10g}", salida=t_out, mult=f"{mult:.4f}", usd20=f"{20 * mult * 0.94 - 20:.2f}",
             motivo=motivo, pico24=f"{pico:.2f}"); medidas += 1
    if r["cadena"] == "bsc":
        mb, mot_b, tb = salida_b(post, p); r.update(mult_b=f"{mb:.4f}", usd20_b=f"{20 * mb * 0.94 - 20:.2f}", motivo_b=mot_b, t_salida_b=tb)
    if r["cadena"] == "robinhood":
        mc_, mot_c, tc = salida_c(post, p); r.update(mult_c=f"{mc_:.4f}", usd20_c=f"{20 * mc_ * 0.94 - 20:.2f}", motivo_c=mot_c, t_salida_c=tc)
    AVISOS.append(f"SALIDA (papel) {r['sym']} | {r['cadena']} | `{r['token']}` | entrada {dt.datetime.fromtimestamp(post[0][0] + 60, dt.UTC):%d-%b %H:%M} UTC | "
                  f"salida {dt.datetime.fromtimestamp(t_out, dt.UTC):%d-%b %H:%M} UTC | {motivo} x{mult:.2f} | {20 * mult * 0.94 - 20:+.1f} USD por 20 | pico 24 h x{pico:.2f}"
                  + (f" | W-3 (mitad x2 + trail 30 %): {r['motivo_b']} x{float(r['mult_b']):.2f} {float(r['usd20_b']):+.1f} USD" if r.get("usd20_b") else "")
                  + (f" | W-4 RH (TP x2 / piso -50 %): {r['motivo_c']} x{float(r['mult_c']):.2f} {float(r['usd20_c']):+.1f} USD" if r.get("usd20_c") else ""))
escribir(SEN, sen, CAMPOS)
# ---------- 3) reporte ----------
def cartera(L, maxab, div, inicio=100.0):
    """Fran 3-dic 15:33: cada cartera empieza con 100 USD (Fran 15:40; antes 200). div=None: entradas fijas de 20; div=5: cada entrada 1/5 del capital (mín 20)."""
    L = sorted((int(r["t_entrada"]), int(r["salida"]), float(r["mult"])) for r in L)
    caja = inicio; ab = []; tom = salt = mx = 0
    for t_in, t_out, m in L:
        for y in [y for y in ab if y[0] <= t_in]: caja += y[1] * y[2] * 0.94; ab.remove(y)
        cap = caja + sum(y[1] for y in ab); tam = 20 if div is None else max(20, cap / div)
        if len(ab) >= maxab or caja < tam: salt += 1; continue
        caja -= tam; ab.append((t_out, tam, m)); tom += 1; mx = max(mx, len(ab))
    return tom, salt, mx, caja + sum(y[1] * y[2] * 0.94 for y in ab)
def cartera_reinv(L, maxab, div, inicio=100.0):
    """Fran (1-ene-2027): medir siempre reinvirtiendo utilidades. Entradas de 20 USD (las de 1/5 del capital siguen con 1/5, mín 20);
    cupos = capital/20 (100 -> 5, 120 -> 6, 140 -> 7), capital = caja + abiertas a costo, tope el máx original de cada cartera."""
    L = sorted((int(r["t_entrada"]), int(r["salida"]), float(r["mult"])) for r in L)
    caja = inicio; ab = []; tom = salt = mx = 0
    for t_in, t_out, m in L:
        for y in [y for y in ab if y[0] <= t_in]: caja += y[1] * y[2] * 0.94; ab.remove(y)
        cap = caja + sum(y[1] for y in ab); tam = 20 if div is None else max(20, cap / div); cupos = min(maxab, int(cap // 20))
        if len(ab) >= cupos or caja < tam: salt += 1; continue
        caja -= tam; ab.append((t_out, tam, m)); tom += 1; mx = max(mx, len(ab))
    return tom, salt, mx, caja + sum(y[1] * y[2] * 0.94 for y in ab)
CARTERAS = [("1/5 del capital, máx 8", 8, 5), ("1/5 del capital, máx 10", 10, 5), ("20 fijo, máx 8", 8, None), ("20 fijo, máx 10", 10, None)]
CART_DESDE = 1798761600   # 2027-01-01 00:00 UTC: reinicio de las 4 carteras con 100 USD (las de 3-dic quebraron el 9-dic)
med = [r for r in sen if r["estado"] == "medido"]
out = []; p_ = out.append
p_(f"FRENTE W (paper, regla congelada) | actualizado {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC | desde 03-dic 16:10 UTC | decisión 20-dic")
p_(f"Evaluados {len(eva)} (de la población {sum(r['poblacion'] == '1' or r['poblacion'] == 1 for r in eva)}) | señales {len(sen)} | medidas {len(med)} | "
   f"esperando 24 h {sum(r['estado'] == 'pendiente' for r in sen)} | sin datos {sum(r['estado'].startswith('sin datos') for r in sen)} | nuevas en esta corrida {nuevas}")
if med:
    u = sorted((float(r["usd20"]) for r in med), reverse=True); ac = sum(r["motivo"] == "TP x2" for r in med)
    p_(f"Acierto (TP x2) {ac}/{len(med)} = {ac/len(med)*100:.0f} % (equilibrio 33 %) | suma 20 USD c/u {sum(u):+.1f} | sin top3 {sum(u[3:]):+.1f}")
    medN = [r for r in med if int(r["t_entrada"]) >= CART_DESDE]
    p_("Las 4 carteras en papel desde 01-ene-2027 00:00 UTC (100 USD c/u, reinvirtiendo: entradas 20 USD, cupos = capital/20 hasta el máx; costos 6 %):")
    for lab, mx_, dv in CARTERAS:
        t, sl, mx, c = cartera_reinv(medN, mx_, dv)
        p_(f"  {lab:24s}: tomadas {t}, saltadas {sl}, máx abiertas {mx} | capital {c:.1f} USD ({c - 100:+.1f}) | cupos ahora {min(mx_, int(c // 20))}")
    medV = [r for r in med if int(r["t_entrada"]) < CART_DESDE]
    p_("  carteras 3-dic → 9-dic (quebradas; regla vieja sin reinvertir cupos, medidas hasta 31-dic): " + " | ".join(
        f"{lab} {cartera(medV, mx_, dv)[3]:.1f} USD" for lab, mx_, dv in CARTERAS))
    for cad in ("solana", "bsc", "robinhood"):
        L = [r for r in med if r["cadena"] == cad]
        if L: p_(f"  {cad}: n {len(L)} | acierto {sum(r['motivo'] == 'TP x2' for r in L)/len(L)*100:.0f} % | {sum(float(r['usd20']) for r in L):+.1f} USD")
    B = [r for r in med if r["cadena"] == "bsc" and r.get("usd20_b")]
    if B:
        # W-3 (Fran 9-dic): prueba en paper, BSC, mitad x2 + trail 30 %. Anotada a 24 h igual que W.
        def linea(L):
            u3 = sorted((float(r["usd20_b"]) for r in L), reverse=True); h = len(L) // 2; Lo = sorted(L, key=lambda r: int(r["ts"]))
            return (f"n {len(L)} | {sum(u3):+.1f} USD (regla W en esos mismos {sum(float(r['usd20']) for r in L):+.1f}) | sin top3 {sum(u3[3:]):+.1f} | "
                    f"mitades {sum(float(r['usd20_b']) for r in Lo[:h]):+.1f} / {sum(float(r['usd20_b']) for r in Lo[h:]):+.1f}")
        B3 = [r for r in B if int(r["ts"]) >= W3_DESDE]
        p_(f"  W-3 PRUEBA (BSC, mitad x2 + trail 30 %, desde 09-dic 09:15 UTC): " + (linea(B3) if B3 else "aún sin medidas"))
        if B3 and all(r.get("t_salida_b") for r in B3):
            t, sl, mx, c = cartera([dict(r, salida=r["t_salida_b"], mult=r["mult_b"]) for r in B3], 10, None)
            p_(f"     cartera W-3 20 fijo máx 10: tomadas {t}, saltadas {sl} | capital {c:.1f} USD ({c - 100:+.1f})")
        p_(f"  W-3 referencia rellenada (BSC 03-dic → 09-dic, misma salida sobre señales ya medidas): " + linea([r for r in B if int(r["ts"]) < W3_DESDE]))
    C4 = [r for r in med if r["cadena"] == "robinhood" and r.get("usd20_c") and int(r["ts"]) >= W4_DESDE]
    if C4:
        u4 = sorted((float(r["usd20_c"]) for r in C4), reverse=True); h4 = len(C4) // 2; Lo4 = sorted(C4, key=lambda r: int(r["ts"]))
        p_(f"  W-4 RH PRUEBA (Robinhood, TP x2 / piso -50 %, desde 09-dic 10:15 UTC): n {len(C4)} | {sum(u4):+.1f} USD (regla W en esos mismos {sum(float(r['usd20']) for r in C4):+.1f}) | "
           f"sin top3 {sum(u4[3:]):+.1f} | mitades {sum(float(r['usd20_c']) for r in Lo4[:h4]):+.1f} / {sum(float(r['usd20_c']) for r in Lo4[h4:]):+.1f}")
        t, sl, mx, c = cartera([dict(r, salida=r["t_salida_c"], mult=r["mult_c"]) for r in C4], 10, None)
        p_(f"     cartera W-4 RH 20 fijo máx 10: tomadas {t}, saltadas {sl} | capital {c:.1f} USD ({c - 100:+.1f})")
    else: p_("  W-4 RH PRUEBA (Robinhood, TP x2 / piso -50 %, desde 09-dic 10:15 UTC): aún sin medidas")
    # 8-dic W-2 (Fran): tokens que solo llegaron por las fuentes nuevas BSC/Robinhood, medidos aparte (la regla no cambia)
    W2T = {t for t, r0 in primera.items() if "w2" in (r0.get("fuente") or "")}
    sen_w2 = [r for r in sen if r["token"] in W2T]; med_w2 = [r for r in med if r["token"] in W2T]
    p_(f"  W-2 (ampliación BSC/Robinhood desde 8-dic): señales {len(sen_w2)} | medidas {len(med_w2)}" + (f" | acierto {sum(r['motivo'] == 'TP x2' for r in med_w2)/len(med_w2)*100:.0f} % | {sum(float(r['usd20']) for r in med_w2):+.1f} USD" if med_w2 else ""))
    cumple = len(med) >= 30 and ac / len(med) >= 0.33 and sum(u[3:]) > 0
    p_(f"Criterio 20-dic (>= 30 medidas, acierto >= 33 %, + sin top3): {'CUMPLE' if cumple else 'no cumple aún'}")
p_("\nSeñales (más recientes primero):")
for r in sorted(sen, key=lambda r: -int(r["ts"]))[:40]:
    res = f"{r['motivo']} x{float(r['mult']):.2f} {float(r['usd20']):+.1f} USD (pico 24 h x{r['pico24']})" if r["estado"] == "medido" else r["estado"]
    p_(f"  {r['hora_utc']} UTC | {r['sym']} | {r['cadena']} | {r['token']} | MC {float(r['mc'])/1e3:.0f}k | puntaje {float(r['puntaje']):.2f} | {res} | https://dexscreener.com/{r['cadena']}/{r['token']}")
open(RES, "w").write("\n".join(out) + "\n")
if AVISOS:   # el workflow lo publica como comentario en el issue del frente W y lo borra
    open(PRE + "_avisos.md", "w").write("\n".join(f"- {a}" for a in AVISOS) + "\n\n" + "\n".join(out[:8]) + "\n")
print("\n".join(out))
