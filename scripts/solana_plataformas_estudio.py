"""Estudio C (Fran 9-dic 12:13 UTC, "aplica a, b, c"): tokens que nacen en Meteora DBC y Raydium LaunchLab (grabador de plataformas desde 7-dic).
Paper, solo lectura. ¿Cuántos suben, cuándo, y los vio nuestro escaneo antes de la subida? Comparado con pump.fun del mismo periodo (grabador Solana).
1) Nacimientos: rama datos-solana-min plat_min/*/*.jsonl.gz (tipo 'nace'); mint del token = primer mint que no es SOL/USDC/USDT.
2) Estado actual DexScreener (lotes de 30): MC, liquidez, volumen 24 h. Cota baja de 'subió': MC hoy >= 100k / 1M (sin velas no sabemos el pico).
3) Velas GT 1 min desde el nacimiento para los que tienen MC hoy >= 50k o vol 24 h >= 100k (tope 150 por plataforma): pico por cierre, minutos
   desde nacer hasta x2 y hasta 0,1M/0,5M/1M de MC, y si el escaneo (universo_escaneos + universo_ligero) lo vio ANTES de ese momento.
Salida: datos/estudios/integral/solana_plataformas_estudio.txt"""
import gzip, glob, json, os, sys, time, csv, collections, urllib.request, datetime as dt
D_DIR = sys.argv[1] if len(sys.argv) > 1 else "gmin"
OUT = "datos/estudios/integral/solana_plataformas_estudio.txt"
QUOTE = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
def get(u, tries=5):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(8 * (i + 1))
        except Exception: time.sleep(4)
    return None
# 9-dic auditoría: el 1.er mint no siempre es el token nuevo (salían RAY, BONK, USD1 como "nacidos"). Igual que el detector del 8-dic:
# el token nuevo es el mint que aparece en < 3 eventos 'nace'; los que aparecen en >= 3 son quotes/plataforma.
FREQ = collections.Counter()
for f in sorted(glob.glob(f"{D_DIR}/plat_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            if '"nace"' not in l: continue
            try: e = json.loads(l)
            except Exception: continue
            for m in set(e.get("mints") or []): FREQ[m] += 1
    except (EOFError, OSError): pass
QUOTE |= {m for m, n in FREQ.items() if n >= 3}
N = {}
for f in sorted(glob.glob(f"{D_DIR}/plat_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: e = json.loads(l)
            except Exception: continue
            if e.get("tipo") != "nace": continue
            ms = [m for m in (e.get("mints") or []) if m not in QUOTE]
            if not ms: continue
            m = ms[0]
            if m not in N: N[m] = dict(plat=e["plat"], t0=e.get("t") or e.get("bt"), quote=next((q for q in (e.get("mints") or []) if q in QUOTE), "otro"))
    except (EOFError, OSError): pass
# pump.fun del mismo periodo (grabador Solana) para comparar
P = {}
for f in sorted(glob.glob(f"{D_DIR}/solana_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            if '"create"' not in l: continue
            try: e = json.loads(l)
            except Exception: continue
            if e.get("txType") == "create" and e["mint"] not in P: P[e["mint"]] = dict(plat="pump.fun", t0=e.get("t"))
    except (EOFError, OSError): pass
t_ini = min(v["t0"] for v in N.values()); t_fin = time.time() - 6 * 3600   # solo nacidos con >= 6 h de vida
N = {m: v for m, v in N.items() if v["t0"] <= t_fin}
P = {m: v for m, v in P.items() if t_ini <= (v["t0"] or 0) <= t_fin}
print("nacimientos", collections.Counter(v["plat"] for v in N.values()), "pump.fun mismo periodo", len(P), flush=True)
# 2) DexScreener
def ds(D):
    toks = list(D)
    for i in range(0, len(toks), 30):
        d = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(toks[i:i + 30])) or []
        for p in d:
            t = p["baseToken"]["address"]
            if t not in D: continue
            mc = p.get("marketCap") or p.get("fdv") or 0; liq = (p.get("liquidity") or {}).get("usd") or 0; vol = (p.get("volume") or {}).get("h24") or 0
            if mc > D[t].get("mc", 0): D[t].update(mc=mc, liq=liq, vol=vol, pool=p["pairAddress"], dex=p.get("dexId"))
        time.sleep(0.25)
ds(N)
import random
muestraP = dict(random.Random(9).sample(sorted(P.items()), min(len(P), 6000)))   # muestra pump.fun para no hacer 300+ llamadas extra
ds(muestraP)
O = []
def p_(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
p_(f"SOLANA PLATAFORMAS - nacidos {dt.datetime.fromtimestamp(t_ini, dt.UTC):%d-%b %H:%M} → {dt.datetime.fromtimestamp(t_fin, dt.UTC):%d-%b %H:%M} UTC (>= 6 h de vida) | estado DexScreener {dt.datetime.now(dt.UTC):%d-%b %H:%M} UTC")
p_("Cota baja (MC de HOY, no el pico): cuántos siguen arriba de cada nivel")
for nom, D in (("meteora_dbc", {m: v for m, v in N.items() if v["plat"] == "meteora_dbc"}), ("raydium_launchlab", {m: v for m, v in N.items() if v["plat"] == "raydium_launchlab"}), ("pump.fun (muestra)", muestraP)):
    n = len(D); con = sum(1 for v in D.values() if v.get("mc"))
    p_(f"  {nom:20s}: nacidos {n} | en DexScreener {con} ({con/n*100 if n else 0:.0f} %) | MC hoy >= 50k {sum(v.get('mc',0) >= 5e4 for v in D.values())} | "
       f">= 100k {sum(v.get('mc',0) >= 1e5 for v in D.values())} ({sum(v.get('mc',0) >= 1e5 for v in D.values())/n*100 if n else 0:.2f} %) | >= 1M {sum(v.get('mc',0) >= 1e6 for v in D.values())} | quote {dict(collections.Counter(v.get('quote','sol') for v in D.values()).most_common(3))}")
# 3) velas de los vivos + cuándo los vio el escaneo
U = {}
for f in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
    if not os.path.exists(f): continue
    for r in csv.DictReader(open(f), delimiter="\t"):
        if (r.get("ts") or "").isdigit() and r.get("token") and (r["token"] not in U or int(r["ts"]) < U[r["token"]]): U[r["token"]] = int(r["ts"])
p_("\nTokens vivos (MC hoy >= 50k o vol 24 h >= 100k), velas GT 1 min desde nacer: pico, minutos a x2 desde su 1.ª vela, y si el escaneo lo vio antes")
for nom in ("meteora_dbc", "raydium_launchlab"):
    V = sorted([(m, v) for m, v in N.items() if v["plat"] == nom and v.get("pool") and (v.get("mc", 0) >= 5e4 or v.get("vol", 0) >= 1e5)], key=lambda x: -x[1].get("mc", 0))[:80]
    filas = []
    for m, v in V:
        vel = []
        for bt in (int(v["t0"]) + 1000 * 60, int(v["t0"]) + 2000 * 60):
            d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{v['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={m}&before_timestamp={bt}")
            if d: vel += d["data"]["attributes"]["ohlcv_list"]
            time.sleep(2.2)
        vel = sorted({tuple(x) for x in vel if x[0] >= v["t0"] - 120})
        if len(vel) < 3: continue
        c0 = vel[0][4]; pico = max(x[4] for x in vel) / c0
        k2 = next((x[0] for x in vel if x[4] >= 2 * c0), None)
        visto = U.get(m)
        filas.append(dict(m=m, pico=pico, min_x2=(k2 - vel[0][0]) / 60 if k2 else None, visto=visto, antes=(visto is not None and k2 is not None and visto < k2), mc=v.get("mc", 0), t0=v["t0"]))
    n = len(filas)
    p_(f"  {nom}: vivos con velas {n} | pico >= x2 {sum(f['pico'] >= 2 for f in filas)} | >= x10 {sum(f['pico'] >= 10 for f in filas)} | "
       f"x2 en <= 5 min {sum(1 for f in filas if f['min_x2'] is not None and f['min_x2'] <= 5)} | escaneo lo vio alguna vez {sum(f['visto'] is not None for f in filas)} | lo vio ANTES de su x2 {sum(f['antes'] for f in filas)}")
    for f in sorted(filas, key=lambda f: -f["mc"])[:10]:
        p_(f"     {f['m']} | MC hoy {f['mc']/1e3:.0f}k | pico x{f['pico']:.1f} | x2 a los {f['min_x2'] if f['min_x2'] is None else round(f['min_x2'])} min | "
           f"escaneo: {'no lo vio' if f['visto'] is None else dt.datetime.fromtimestamp(f['visto'], dt.UTC).strftime('%d-%b %H:%M') + (' (antes del x2)' if f['antes'] else ' (después)')} | https://dexscreener.com/solana/{f['m']}")
open(OUT, "w").write("\n".join(O) + "\n")
