"""FRENTE W-R: REEVALUADOR cada 5 min (paper). Fran 9-dic 13:57 UTC (tarjeta "Armarlo ya solo BSC + Robinhood").
No compra, no toca billeteras. NO cambia la regla W congelada: el modelo es el mismo (datos/frente_w_modelo.json, corte 0,320).

Hueco que cubre: frente_w.py puntúa cada token SOLO en su 1.ª vista. Un token que en ese momento estaba fuera de la población
o bajo el corte nunca se vuelve a mirar (caso Blip 6-dic). W-R lo vuelve a puntuar cada 5 min con datos frescos de DexScreener.

1) CANDIDATOS: tokens BSC y Robinhood de datos/frente_w_evaluados.tsv con senal=0 (fuera de población o bajo corte),
   vistos desde WR_DESDE - 6 h, con edad <= 6 h ahora, que no sean señal W ni señal W-R ya. Se descartan si el MC cayó
   >= 80 % desde la 1.ª vista (criterio, propuesto a Fran 9-dic).
2) CADA CICLO: DexScreener tokens/v1 (lotes de 30), mismo pool que el escaneo (mayor liquidez) y edad por el par más viejo.
   Población igual que W (MC <= 4,4M, edad <= 6 h, liq >= 15k, liq/MC <= 138 %, c1 <= 1e5). Variables iguales a W; en BSC/RH
   el escaneo no trae holders/Jupiter (quedan en la mediana como en W). Puntaje >= corte = señal W-R (una por token).
3) MEDIR a 24 h (velas GT 1 min, entrada = cierre del 1.er minuto desde la señal, llenado realista min(cierre, apertura sig.)):
   BSC con la salida W-3 (mitad x2 + trail 30 %, piso -35 %), Robinhood con W-4 (TP x2 / piso -50 %);
   de referencia también la regla W (TP x2 / piso -35 %).
Archivos: datos/frente_wr.tsv (señales), datos/frente_wr_estado.tsv (último/máx puntaje por token), datos/frente_wr_resumen.txt,
datos/frente_wr_avisos.md (el workflow lo publica en el issue del frente W y lo borra).
1-ene-2027 FILTRO ANTI-RUG (scripts/filtro_rug.py) al crear cada señal: compras de los últimos 4 min en el pool (grupo del
creador = billeteras en >=10 tokens o vía 0x37dc/0xcc856ec1). Columnas filtro_rug / filtro_det. Solo entra (aviso ENTRADA) si
pasa; las rechazadas se miden igual a 24 h en sombra para saber cuánto evitó. El bot (bot_wr.py) vuelve a revisar al entrar."""
import csv, json, os, time, math, collections, statistics as st, datetime as dt, urllib.request, urllib.error, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import filtro_rug as FR   # 1-ene: filtro anti-rug
WR_DESDE = int(os.environ.get("WR_DESDE", 1796825700))   # 2026-12-09 14:15 UTC
M = json.load(open("datos/frente_w_modelo.json"))
PRE = os.environ.get("WR_PREFIJO", "datos/frente_wr")
SEN = PRE + ".tsv"; EST = PRE + "_estado.tsv"; RES = PRE + "_resumen.txt"; AVI = PRE + "_avisos.md"
CAD = ("bsc", "robinhood")
CAMPOS = ["ts", "hora_utc", "cadena", "token", "sym", "mc", "liq", "edad_h", "puntaje", "visto_ts", "mc_visto", "motivo_w", "estado", "pool",
          "t_entrada", "p_entrada", "pico24", "medido_utc", "mult", "usd20", "motivo", "t_salida", "mult_w", "usd20_w", "motivo_w24", "filtro_rug", "filtro_det"]
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
def leer(f): return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
def escribir(f, filas, campos):
    with open(f + ".tmp", "w", newline="") as h:
        w = csv.DictWriter(h, campos, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(filas)
    os.replace(f + ".tmp", f)
def get(u, tries=4):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception: time.sleep(4)
    return None
pf = {}
try: pf = {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in json.load(open("datos/estudios/temperatura/pumpfun_vol.json"))["totalDataChart"]}
except Exception: pass
def temp(d):
    y = d - dt.timedelta(days=1); prev = [pf[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in pf]
    return pf[y] / st.median(prev) if y in pf and len(prev) >= 20 else None
def puntaje(x):   # idéntico a frente_w.py
    z = M["intercepto"]
    for k, med, mu, sd, c in zip(M["keys"], M["mediana"], M["media"], M["escala"], M["coef"]):
        v = x.get(k); v = med if v is None or (isinstance(v, float) and math.isnan(v)) else v
        z += (v - mu) / sd * c
    return 1 / (1 + math.exp(-z))
# salidas: copias exactas de frente_w.py (W-3 BSC y W-4 RH) + regla W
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
def salida_w(post, p):
    for j in range(1, len(post)):
        c = post[j][4]; nx = post[j + 1][1] if j + 1 < len(post) else c
        if c >= 2 * p or c < 0.65 * p: return min(c, nx) / p, ("TP x2" if c >= 2 * p else "piso -35 %"), post[j][0]
    return post[-1][4] / p, "fin 24 h", post[-1][0]
def limpiar(v):   # igual que frente_w.py
    lim = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        lim.append(c)
    return lim
ahora = time.time(); AVISOS = []
sen = leer(SEN); ya_wr = {r["token"].lower() for r in sen}
ya_w = {r["token"].lower() for r in leer("datos/frente_w.tsv")}
# ---------- 1) candidatos ----------
primera = {}
for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    for r in leer(f):
        if r.get("cadena") in CAD and (r.get("ts") or "").isdigit() and r.get("token"):
            if r["token"] not in primera or int(r["ts"]) < int(primera[r["token"]]["ts"]): primera[r["token"]] = r
CANDS = {}
for e in leer("datos/frente_w_evaluados.tsv"):
    if e["cadena"] not in CAD or e["senal"] != "0" or e["token"].lower() in ya_w or e["token"].lower() in ya_wr: continue
    ts = int(e["ts"])
    if ts < WR_DESDE - 6 * 3600: continue
    r = primera.get(e["token"]); ed0 = num(r["edad_h"]) if r else None
    if ed0 is None or ed0 + (ahora - ts) / 3600 > 6: continue
    CANDS[e["token"]] = dict(cadena=e["cadena"], visto_ts=ts, mc_visto=num(e["mc"]) or 0,
                             motivo_w=("fuera de población" if e["poblacion"] in ("0", 0) else f"bajo corte ({e['puntaje']})"))
# ---------- 2) reevaluar ----------
CONTEO = {k: FR.Conteo(k, bajar=False) for k in CAD}
est = {r["token"]: r for r in leer(EST)}
nuevas = 0; evaluados = 0; en_pobl = 0
if ahora >= WR_DESDE:
    for cad in CAD:
        toks = [t for t, c in CANDS.items() if c["cadena"] == cad]
        for i in range(0, len(toks), 30):
            # 9-dic 20:56: con 4 reintentos un DexScreener lento (429 mientras corre el escaneo) alargó un ciclo a 27 min; 2 intentos y se sigue
            d = get(f"https://api.dexscreener.com/tokens/v1/{cad}/" + ",".join(toks[i:i + 30]), tries=2) or []
            time.sleep(0.35)
            best = {}
            for p in d:
                a = p["baseToken"]["address"]; liq = (p.get("liquidity") or {}).get("usd") or 0
                e = best.setdefault(a.lower(), {"minCreated": 1e20})
                if p.get("pairCreatedAt"): e["minCreated"] = min(e["minCreated"], p["pairCreatedAt"])
                if "p" not in e or liq > ((e["p"].get("liquidity") or {}).get("usd") or 0): e["p"] = p
            for tok in toks[i:i + 30]:
                e = best.get(tok.lower())
                if not e or "p" not in e: continue
                p = e["p"]; c = CANDS[tok]; evaluados += 1
                mc = p.get("marketCap") or p.get("fdv") or 0; liq = (p.get("liquidity") or {}).get("usd") or 0
                edad = (ahora * 1000 - e["minCreated"]) / 3.6e6 if e["minCreated"] < 1e20 else None
                tx = (p.get("txns") or {}).get("m5") or {}; b, s = tx.get("buys", 0), tx.get("sells", 0)
                pc = p.get("priceChange") or {}; v5 = (p.get("volume") or {}).get("m5") or 0
                c1 = pc.get("h1") or 0; c5 = pc.get("m5") or 0; bs = b / s if s else (99 if b else 0)
                liq_mc = liq / mc * 100 if liq and mc else None
                cae80 = bool(c["mc_visto"] and mc and mc < 0.2 * c["mc_visto"])
                pobl = bool(mc and mc <= 4.4e6 and edad is not None and edad <= 6 and liq and liq >= 15000 and (liq_mc is None or liq_mc <= 138) and c1 <= 1e5) and not cae80
                s_ = None
                if pobl:
                    en_pobl += 1
                    x = dict(mc=mc, liq_mc=liq_mc, c1=c1, c5=c5, v5mc=v5 / mc * 100, bs5=bs, sol=0, bsc=1 if cad == "bsc" else 0, edad=edad,
                             holders=None, hchg1h=None, hchg5m=None, netos1h=None, org1h=None, traders1h=None, oscore=None, top=None,
                             temp=temp(dt.datetime.fromtimestamp(ahora, dt.UTC).date()), hip=0, hip_reciente=0,
                             ret_k=0, max_k=0, dd_k=0, volmc_k=0, verdes_k=0)
                    s_ = puntaje(x)
                q = est.get(tok) or dict(token=tok, cadena=cad, sym=p["baseToken"].get("symbol", ""), n_eval=0, n_pobl=0, max_puntaje="")
                q.update(n_eval=int(q["n_eval"]) + 1, n_pobl=int(q["n_pobl"]) + int(pobl), ult_ts=int(ahora), ult_mc=round(mc), ult_liq=round(liq),
                         ult_puntaje=("" if s_ is None else f"{s_:.4f}"),
                         max_puntaje=(f"{max(s_, num(q['max_puntaje']) or 0):.4f}" if s_ is not None else q["max_puntaje"]))
                est[tok] = q
                if s_ is not None and s_ >= M["corte"] and tok.lower() not in ya_wr:
                    hora = dt.datetime.fromtimestamp(ahora, dt.UTC).strftime("%Y-%m-%d %H:%M")
                    fr_m, fr_d = FR.revisar_pool(cad, p.get("pairAddress", ""), tok, CONTEO[cad])
                    sen.append(dict(filtro_rug=fr_m, filtro_det=fr_d, ts=int(ahora), hora_utc=hora, cadena=cad, token=tok, sym=p["baseToken"].get("symbol", ""), mc=round(mc), liq=round(liq),
                                    edad_h=f"{edad:.2f}", puntaje=f"{s_:.4f}", visto_ts=c["visto_ts"], mc_visto=round(c["mc_visto"]), motivo_w=c["motivo_w"],
                                    estado="pendiente", pool=p.get("pairAddress", ""))); ya_wr.add(tok.lower()); nuevas += 1
                    sal = "mitad x2 + trail 30 % / piso -35 % (W-3)" if cad == "bsc" else "TP x2 / piso -50 % (W-4 RH)"
                    if fr_m != "pasa":
                        AVISOS.append(f"NO ENTRA (papel) [W-R filtro anti-rug: {fr_m}, {fr_d}] {hora} UTC | {p['baseToken'].get('symbol', '')} | {cad} | `{tok}` | https://dexscreener.com/{cad}/{tok}")
                        continue
                    AVISOS.append(f"ENTRADA (papel) [W-R reevaluación] {hora} UTC | {p['baseToken'].get('symbol', '')} | {cad} | `{tok}` | MC {mc/1e3:.0f}k | "
                                  f"puntaje {s_:.2f} (en la 1.ª vista: {c['motivo_w']}, MC {c['mc_visto']/1e3:.0f}k) | {sal} | se mide a las 24 h | https://dexscreener.com/{cad}/{tok}")
    vivos = {t for t in CANDS} | {r["token"] for r in sen}
    escribir(EST, [q for t, q in est.items() if t in vivos or int(q.get("ult_ts") or 0) > ahora - 2 * 86400],
             ["token", "cadena", "sym", "n_eval", "n_pobl", "ult_ts", "ult_mc", "ult_liq", "ult_puntaje", "max_puntaje"])
# ---------- 3) medir ----------
medidas = 0
for r in sen:
    if r["estado"] not in ("pendiente", "sin datos") or ahora < int(r["ts"]) + 86400 + 600: continue
    ts = int(r["ts"]); pool = r.get("pool"); v = []; fallo = False
    for bt in (ts + 1000 * 60, ts + 1450 * 60):
        d = get(f"https://api.geckoterminal.com/api/v2/networks/{r['cadena']}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={bt}")
        if d: v += d["data"]["attributes"]["ohlcv_list"]
        else: fallo = True
        time.sleep(2.1)
    if fallo and v: continue
    v = limpiar(sorted({tuple(c) for c in v if ts - 600 <= c[0] <= ts + 86400}))
    post = [c for c in v if c[0] >= ts]
    r["medido_utc"] = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M")
    # 9-dic (1000POE): si el pool nace después de la señal o la 1.ª vela llega > 10 min tarde, no hay precio de entrada real
    if len(post) < 3 or not post[0][4] or post[0][0] > ts + 600:
        r["estado"] = "sin datos" if ahora < ts + 3 * 86400 else "sin datos final"; continue
    p = post[0][4]; pico = max(c[4] for c in post[1:]) / p
    if pico > 200: r["estado"] = "dato raro x200"; continue
    m, mot, t_out = salida_b(post, p) if r["cadena"] == "bsc" else salida_c(post, p)
    mw, motw, _ = salida_w(post, p)
    r.update(estado="medido", t_entrada=post[0][0] + 60, p_entrada=f"{p:.10g}", pico24=f"{pico:.2f}", mult=f"{m:.4f}", usd20=f"{20 * m * 0.94 - 20:.2f}",
             motivo=mot, t_salida=t_out, mult_w=f"{mw:.4f}", usd20_w=f"{20 * mw * 0.94 - 20:.2f}", motivo_w24=motw); medidas += 1
    AVISOS.append(f"SALIDA (papel) [W-R] {r['sym']} | {r['cadena']} | `{r['token']}` | entrada {dt.datetime.fromtimestamp(post[0][0] + 60, dt.UTC):%d-%b %H:%M} UTC | "
                  f"salida {dt.datetime.fromtimestamp(t_out, dt.UTC):%d-%b %H:%M} UTC | {mot} x{m:.2f} | {20 * m * 0.94 - 20:+.1f} USD por 20 | "
                  f"regla W en el mismo: {motw} {20 * mw * 0.94 - 20:+.1f} | pico 24 h x{pico:.2f}")
escribir(SEN, sen, CAMPOS)
# ---------- 4) reporte ----------
med = [r for r in sen if r["estado"] == "medido"]
out = []; p_ = out.append
p_(f"FRENTE W-R reevaluador cada 5 min (paper; BSC con salida W-3, Robinhood con W-4; modelo W congelado) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC | desde 09-dic 14:15 UTC")
p_(f"Ciclo: candidatos {len(CANDS)} (bsc {sum(c['cadena'] == 'bsc' for c in CANDS.values())}, robinhood {sum(c['cadena'] == 'robinhood' for c in CANDS.values())}) | "
   f"con datos DS {evaluados} | en población {en_pobl} | señales nuevas {nuevas} | total señales {len(sen)} | medidas {len(med)} | esperando 24 h {sum(r['estado'] == 'pendiente' for r in sen)}")
for cad in CAD:
    L = [r for r in med if r["cadena"] == cad]
    if not L: p_(f"  {cad}: aún sin medidas"); continue
    u = sorted((float(r["usd20"]) for r in L), reverse=True); g = sum(x for x in u if x > 0); pe = sum(x for x in u if x <= 0)
    Lo = sorted(L, key=lambda r: int(r["ts"])); h = len(Lo) // 2
    p_(f"  {cad}: n {len(L)} | acierto {sum(r['motivo'].startswith(('TP', 'mitad')) for r in L)/len(L)*100:.0f} % | ganancias {g:+.1f} / pérdidas {pe:+.1f} | "
       f"neto {sum(u):+.1f} USD (regla W en los mismos {sum(float(r['usd20_w']) for r in L):+.1f}) | sin top3 {sum(u[3:]):+.1f} | "
       f"mitades {sum(float(r['usd20']) for r in Lo[:h]):+.1f} / {sum(float(r['usd20']) for r in Lo[h:]):+.1f}")
FRM = [r for r in med if r.get("filtro_rug")]
if FRM:
    p_("FILTRO ANTI-RUG (desde 1-ene; solo entra si pasa; las rechazadas se miden en sombra para saber cuánto evitó):")
    for m in ["pasa"] + sorted({r["filtro_rug"] for r in FRM} - {"pasa"}):
        u = [float(r["usd20"]) for r in FRM if r["filtro_rug"] == m]
        if u: p_(f"  {m}: n {len(u)} | neto {sum(u):+.1f} USD | sin top3 {sum(sorted(u)[:-3]) if len(u) > 3 else 0:+.1f}")
p_("Señales W-R (más recientes primero):")
for r in sorted(sen, key=lambda r: -int(r["ts"]))[:30]:
    res = f"{r['motivo']} x{float(r['mult']):.2f} {float(r['usd20']):+.1f} USD (pico x{r['pico24']})" if r["estado"] == "medido" else r["estado"]
    p_(f"  {r['hora_utc']} UTC | {r['sym']} | {r['cadena']} | {r['token']} | MC {float(r['mc'])/1e3:.0f}k | puntaje {float(r['puntaje']):.2f} | 1.ª vista: {r['motivo_w']} | {res} | https://dexscreener.com/{r['cadena']}/{r['token']}")
open(RES, "w").write("\n".join(out) + "\n")
if AVISOS:
    with open(AVI, "a") as h: h.write("\n".join(f"- {a}" for a in AVISOS) + "\n")
print("\n".join(out[:4]))
