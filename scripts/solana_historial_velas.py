"""Estudio Solana (aparte, paper). Fran 4-dic 22:39 UTC: "estudia los que duraron más de 20 minutos en todo el historial de la red solana".
Universo: TODOS los tokens Solana que vio el escaneo (datos/universo_escaneos.tsv, 18-nov → hoy), sin filtrar por resultado.
Para cada uno baja velas GT de 1 min DESDE SU NACIMIENTO: pool pump-fun (curva) y pool principal después (pumpswap/raydium/meteora),
cada uno hasta 1000 min desde su creación. Así se sabe quién duró más de 20 min y qué pasó después. Sharded y reanudable.
Salida: datos/estudios/solana_hist/velas_XX.jsonl.gz {tok, sym, visto_ts, pools:[{pool, dex, creado, v}]}. Solo lectura."""
import csv, json, os, time, gzip, random, urllib.request, urllib.error, datetime as dt
SH = int(os.environ.get("SHARD", 0)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 3000))
MUESTRA = int(os.environ.get("MUESTRA", 0)); PAUSA = float(os.environ.get("PAUSA", 2.1))
DIR = os.environ.get("SALIDA", "datos/estudios/solana_hist"); os.makedirs(DIR, exist_ok=True)
OUT = f"{DIR}/velas_{SH:02d}.jsonl.gz"
first = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if r["token"] and r["cadena"] == "solana": first.setdefault(r["token"], r)
toks = sorted(first)
if os.environ.get("MODO") == "creadores":
    # Fran 5-dic 15:59 UTC: histórico más largo. Tokens del estudio de creadores (historial de un año de las billeteras A) nacidos en los
    # últimos 175 días (GeckoTerminal público solo da 180 días). Incluye los que murieron: sin el sesgo del escaneo.
    toks = []
    for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t"):
        if r["creado"] and float(r["creado"]) / 1000 >= time.time() - 175 * 86400:
            toks.append(r["token"]); first.setdefault(r["token"], {"sym": r["sym"], "ts": int(float(r["creado"]) / 1000), "edad_h": ""})
    toks = sorted(set(toks))
if os.environ.get("MODO") == "hora":
    # prioridad (4-dic): primero los que el escaneo vio con MC >= 30k alguna vez (~4.050), luego el resto en orden aleatorio fijo
    mx = {}
    for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
        if r["cadena"] == "solana" and r["token"]:
            try: mx[r["token"]] = max(mx.get(r["token"], 0), float(r["mc"] or 0))
            except ValueError: pass
    resto = [t for t in toks if mx.get(t, 0) < 30000]; random.Random(11).shuffle(resto)
    toks = sorted([t for t in toks if mx.get(t, 0) >= 30000], key=lambda t: -mx[t]) + resto
PRIO = "datos/estudios/solana_hist/prioridad_minuto.txt" if os.environ.get("MODO") == "minuto_prio" else None
if PRIO and os.path.exists(PRIO):
    # 5-dic (embudo Fran 12:31-12:33): solo la lista priorizada (picos >= 0,04M nacidos en la ventana, sin falsos), en su orden
    toks = [t for t in open(PRIO).read().split() if t in first]
if os.environ.get("MODO") in ("dias14", "vida"):
    # Fran 5-dic 18:14 UTC: "extender a 14 días al minuto solo los tokens que pasaron 0,1M" (embudo 0,1-0,5/0,5-1/1-2/2-4M+).
    # Lista: memes nacidos en la ventana, sin falsos, MC máx sostenido >= 0,1M (solana_grupos_mc.py) -> prioridad_14d.txt (mayor MC primero).
    toks = [t for t in open("datos/estudios/solana_hist/prioridad_14d.txt").read().split() if t in first]
if MUESTRA: random.Random(7).shuffle(toks); toks = toks[:MUESTRA]
toks = toks[SH::NS]
def _repara(fn):
    """5-dic: un corte deja el último bloque gzip truncado y todo lo que se agrega después queda ilegible; se reescribe limpio."""
    if not os.path.exists(fn): return
    ok = []
    try:
        for l in gzip.open(fn, "rt"): ok.append(l)
        return
    except Exception: pass
    with gzip.open(fn, "wt") as g:
        for l in ok:
            if l.endswith("\n"): g.write(l)
_repara(OUT)
hecho = set()
import glob as _g
for fn in _g.glob(f"{DIR}/velas_*.jsonl.gz"):  # lo ya bajado en cualquier shard
    try:
        for l in gzip.open(fn, "rt"):
            try: hecho.add(json.loads(l)["tok"])
            except ValueError: pass
    except Exception: pass
toks = [t for t in toks if t not in hecho]
def get(u, tries=6):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(6 * (i + 1))
        except Exception: time.sleep(4)
    return None
def sec(x):
    try: return dt.datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError: return None
G = "https://api.geckoterminal.com/api/v2/networks/solana"
MODO = os.environ.get("MODO", "minuto")
f = gzip.open(OUT, "at"); n = 0
for t in toks:
    if MODO == "hora":
        # Fran 4-dic 23:27 UTC: "24 h es poco, analiza el token como un todo hasta su pico, caídas y subidas, con holders y temática".
        # Velas de 1 HORA de toda su vida (hasta 1000 h ≈ 41 días, cubre desde el 18-nov) del pool principal + info del token
        # (holders hoy y su reparto, categorías GT, autoridad de mint/freeze, gt_score) + estado del pool hoy (liquidez, trades 24 h).
        if time.time() > FIN: break
        d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(PAUSA)
        P = []
        for p in (d or {}).get("data") or []:
            a = p.get("attributes") or {}; dex = (((p.get("relationships") or {}).get("dex") or {}).get("data") or {}).get("id")
            P.append(dict(pool=a.get("address"), dex=dex, creado=sec(a.get("pool_created_at")), liq=float(a.get("reserve_in_usd") or 0),
                          fdv=float(a.get("fdv_usd") or 0), tx24=(a.get("transactions") or {}).get("h24"), vol24=(a.get("volume_usd") or {}).get("h24")))
        P = [p for p in P if p["pool"] and p["creado"]]
        for p in sorted(P, key=lambda p: -p["liq"])[:2]:
            v = get(f"{G}/pools/{p['pool']}/ohlcv/hour?aggregate=1&limit=1000&currency=usd&token={t}"); time.sleep(PAUSA)
            p["vh"] = sorted(((v or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []))
        info = (get(f"{G}/tokens/{t}/info") or {}).get("data", {}).get("attributes", {}); time.sleep(PAUSA)
        info = {k: info.get(k) for k in ("name", "holders", "categories", "mint_authority", "freeze_authority", "gt_score", "description", "twitter_handle", "websites")}
        f.write(json.dumps({"tok": t, "sym": first[t]["sym"], "visto_ts": int(first[t]["ts"]), "edad_visto_h": first[t]["edad_h"], "pools": P, "info": info}) + "\n"); f.flush(); n += 1
        continue
    if MODO == "vida":
        # Fran 5-dic 18:22 UTC: "3-4 días velas de 1 minuto, el resto de la vida del token velas de 5 minutos (1 semana, 1 mes, 1 año)".
        # Pool principal (no curva pump-fun, mayor liquidez): 1 min desde su creación hasta 4 días (páginas de 1000 min), luego 5 min
        # (páginas de 1000 velas = 3,5 días) hasta hoy (GT público: 180 días). En 5 min corta tras 2 páginas seguidas vacías (~7 días sin
        # trades; criterio). Guarda v (1 min) y v5 (5 min).
        if time.time() > FIN: break
        d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(PAUSA)
        P = []
        for p in (d or {}).get("data") or []:
            a = p.get("attributes") or {}; dex = (((p.get("relationships") or {}).get("dex") or {}).get("data") or {}).get("id")
            P.append(dict(pool=a.get("address"), dex=dex, creado=sec(a.get("pool_created_at")), liq=float(a.get("reserve_in_usd") or 0)))
        P = [p for p in P if p["pool"] and p["creado"]]
        P = sorted([p for p in P if p["dex"] != "pump-fun"] or P, key=lambda p: -p["liq"])[:1]
        for p in P:
            c0 = int(p["creado"]); fin1 = c0 + 4 * 86400; V, V5, pag = {}, {}, 0
            desde = c0
            while desde < fin1 and desde < time.time():
                hasta = min(desde + 1000 * 60, fin1)
                v = get(f"{G}/pools/{p['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={hasta}")
                time.sleep(PAUSA); pag += 1
                for c in ((v or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []):
                    if desde <= c[0] < hasta: V[c[0]] = c
                desde = hasta
            vacias = 0; desde = fin1
            while desde < time.time() and desde < c0 + 180 * 86400:
                hasta = desde + 1000 * 300
                v = get(f"{G}/pools/{p['pool']}/ohlcv/minute?aggregate=5&limit=1000&currency=usd&token={t}&before_timestamp={hasta}")
                time.sleep(PAUSA); pag += 1
                L = [c for c in ((v or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if desde <= c[0] < hasta]
                for c in L: V5[c[0]] = c
                vacias = 0 if L else vacias + 1
                if vacias >= 2: break
                desde = hasta
            p["v"] = [V[k] for k in sorted(V)]; p["v5"] = [V5[k] for k in sorted(V5)]; p["paginas"] = pag
        f.write(json.dumps({"tok": t, "sym": first[t]["sym"], "visto_ts": int(first[t]["ts"]), "edad_visto_h": first[t]["edad_h"], "pools": P}) + "\n"); f.flush(); n += 1
        continue
    if time.time() > FIN: break
    d = get(f"{G}/tokens/{t}/pools?page=1"); time.sleep(PAUSA)
    P = []
    for p in (d or {}).get("data") or []:
        a = p.get("attributes") or {}; dex = (((p.get("relationships") or {}).get("dex") or {}).get("data") or {}).get("id")
        P.append(dict(pool=a.get("address"), dex=dex, creado=sec(a.get("pool_created_at")), liq=float(a.get("reserve_in_usd") or 0)))
    P = [p for p in P if p["pool"] and p["creado"]]
    elegidos = []
    curva = sorted([p for p in P if p["dex"] == "pump-fun"], key=lambda p: p["creado"])[:1]
    resto = sorted([p for p in P if p["dex"] != "pump-fun"], key=lambda p: -p["liq"])[:1]
    for p in curva + resto:
        v = get(f"{G}/pools/{p['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={t}&before_timestamp={int(p['creado']) + 1000 * 60}")
        time.sleep(PAUSA)
        p["v"] = sorted(c for c in ((v or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if c[0] >= p["creado"] - 60)
        elegidos.append(p)
    f.write(json.dumps({"tok": t, "sym": first[t]["sym"], "visto_ts": int(first[t]["ts"]), "edad_visto_h": first[t]["edad_h"], "pools": elegidos}) + "\n"); f.flush(); n += 1
f.close(); print("shard", SH, "nuevos", n, "pendientes", len(toks) - n)
