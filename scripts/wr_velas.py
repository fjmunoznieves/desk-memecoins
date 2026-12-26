"""26-dic (Fran: PHVA = buscar cómo mejorar W-R, no cerrarla). Velas GT 1 min de cada entrada W-R (BSC y RH) desde 9-dic:
desde 10 min antes de la entrada hasta ~16 h después. Solo lectura, paper. Caché: datos/estudios/wr_mejora/velas.json.gz"""
import csv, json, gzip, os, time, urllib.request
D = "datos/estudios/wr_mejora/"; os.makedirs(D, exist_ok=True); F = D + "velas.json.gz"
cache = json.load(gzip.open(F)) if os.path.exists(F) else {}
R = [r for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t") if r["t_entrada"] and r["pool"]]
ahora = int(time.time()); hechos = 0; t0 = time.time()
def get(u):
    for i in range(5):
        try:
            q = urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"})
            return json.load(urllib.request.urlopen(q, timeout=30))
        except Exception as e:
            if "429" in str(e): time.sleep(20 * (i + 1))
            else: time.sleep(3)
    return None
vistos = set()
for r in R:
    k = r["cadena"].lower() + "|" + r["token"]
    if k in vistos: continue
    vistos.add(k)
    te = int(r["t_entrada"])
    if k in cache and cache[k].get("completo"): continue
    if time.time() - t0 > 4.5 * 3600: break
    cad = "bsc" if r["cadena"].lower() == "bsc" else "robinhood"
    bt = min(te + 990 * 60, ahora)
    d = get(f"https://api.geckoterminal.com/api/v2/networks/{cad}/pools/{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={bt}")
    v = sorted(d["data"]["attributes"]["ohlcv_list"]) if d else []
    cache[k] = dict(te=te, pe=float(r["p_entrada"] or 0), sym=r["sym"], pool=r["pool"], v=[x for x in v if x[0] >= te - 600], completo=bool(d) and ahora > te + 990 * 60)
    hechos += 1; time.sleep(2.2)
    if hechos % 25 == 0: json.dump(cache, gzip.open(F, "wt")); print("progreso", hechos, len(vistos), flush=True)
json.dump(cache, gzip.open(F, "wt"))
print("listo", hechos, "nuevos | total", len(cache), "| con velas", sum(1 for c in cache.values() if c["v"]))
