"""Holders BSC / Robinhood (Fran OK 10-dic 00:13 UTC, "a y b": propuesta 4 de la revisión). Paper, SOLO REGISTRO: no entra al modelo W
ni cambia ninguna regla. Corre en cada ciclo del frente W-R (frente_wr.yml, desde GitHub porque GoPlus está bloqueado en el sandbox).
Para cada token BSC/RH evaluado EN POBLACIÓN por W (y cada señal W-R), apenas aparece, guarda una foto de holders:
GeckoTerminal token info (holders, top10, honeypot; BSC y RH) + GoPlus (solo BSC: top10 sin pools, mayor holder, impuestos, LP bloqueada).
Salida: datos/frente_w_holders.tsv (una fila por token, la primera foto). Tope de tiempo por ciclo para no atrasar el W-R."""
import csv, os, sys, time, datetime as dt
sys.path.insert(0, "scripts")
import seguridad
DESDE = int(os.environ.get("HOLDERS_DESDE", 1796861700))   # 2026-12-10 00:15 UTC: solo tokens vistos desde que se activó
TOPE_S = float(os.environ.get("HOLDERS_TOPE_S", 60)); MAX_TOK = int(os.environ.get("HOLDERS_MAX", 8))
_get = seguridad.get
seguridad.get = lambda url, tries=2: _get(url, tries=tries)   # menos reintentos: el ciclo W-R es de 5 min
F = os.environ.get("HOLDERS_F", "datos/frente_w_holders.tsv")
CAMPOS = ["ts_visto", "ts_foto", "min_desde_visto", "cadena", "token", "sym", "origen", "holders", "top10_gt", "honeypot", "top10_gp",
          "mayor_pct", "buy_tax", "sell_tax", "lp_bloq_pct", "fallos"]
leer = lambda f: list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
hechos = {r["token"] for r in leer(F)}
cand = {}
for r in leer("datos/frente_w_evaluados.tsv"):
    if r["cadena"] in ("bsc", "robinhood") and r["poblacion"] == "1" and int(r["ts"]) >= DESDE and r["token"] not in hechos:
        cand[r["token"]] = (int(r["ts"]), r["cadena"], r["sym"], "W poblacion")
for r in leer("datos/frente_wr.tsv"):
    if r.get("cadena") in ("bsc", "robinhood") and int(float(r["ts"])) >= DESDE and r["token"] not in hechos and r["token"] not in cand:
        cand[r["token"]] = (int(float(r["ts"])), r["cadena"], r.get("sym", ""), "senal W-R")
orden = sorted(cand.items(), key=lambda kv: -kv[1][0])[:MAX_TOK]   # lo más reciente primero (foto lo más cerca posible de verlo)
nuevas = []; t0 = time.time()
for tok, (ts, cad, sym, origen) in orden:
    if time.time() - t0 > TOPE_S: break
    try:
        # no se usa revisar(): con GoPlus "sin datos" revienta (ginfo["goplus"] es texto); aquí cada fuente por separado
        f, info = seguridad._evm(cad, tok)
        gf, ginfo = seguridad._goplus(cad, tok)
        f = f + [x for x in gf if x not in f]; info = {**info, **ginfo}
    except Exception as e:
        f, info = [f"error {type(e).__name__}"], {}
    gp = info.get("goplus") if isinstance(info.get("goplus"), dict) else {}   # GoPlus sin datos -> texto "sin datos"
    ahora = int(time.time())
    nuevas.append(dict(ts_visto=ts, ts_foto=ahora, min_desde_visto=round((ahora - ts) / 60, 1), cadena=cad, token=tok, sym=sym, origen=origen,
                       holders=info.get("holders", ""), top10_gt=info.get("top10", ""), honeypot=info.get("honeypot", ""),
                       top10_gp=gp.get("top10_gp", ""), mayor_pct=gp.get("mayor", ""), buy_tax=gp.get("buy_tax", ""), sell_tax=gp.get("sell_tax", ""),
                       lp_bloq_pct=gp.get("lp_bloq", ""), fallos=",".join(f)))
if nuevas:
    nuevo = not os.path.exists(F)
    with open(F, "a", newline="") as h:
        w = csv.DictWriter(h, CAMPOS, delimiter="\t", extrasaction="ignore")
        if nuevo: w.writeheader()
        w.writerows(nuevas)
print(f"holders: candidatos {len(cand)} | fotos nuevas {len(nuevas)} | con holders {sum(1 for n in nuevas if n['holders'] not in ('', None))} | {time.time() - t0:.0f} s")
