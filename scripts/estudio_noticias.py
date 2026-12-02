# Estudio noticias/eventos (Fran 2-dic 14:31 UTC): ¿los tokens que pasaron a >=1M tuvieron un evento del mundo real
# (noticia o pico de interés) justo antes o al lanzar, más que los que no pasaron de 500k? Solo lectura, gratis.
# Universo: pump con pool (datos/estudios/creadores). G = mc_max >=1M; C = muestra azar (seed 11) del mismo tamaño con mc_max <500k.
# Palabra = ticker. Fuentes: Wikipedia (título por opensearch + vistas diarias, cubre todo el año) y GDELT
# (artículos por día, la API solo cubre ~3 meses atrás). Sin umbrales: se guarda la serie y el análisis compara G vs C.
import csv, glob, json, os, random, time, urllib.parse, urllib.request, datetime as dt
UA = {"User-Agent": "desk-estudio-noticias/1.0 (investigacion; sin datos personales)"}
D = "datos/estudios/noticias"

def get(url, tries=4, pausa=1.0):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                b = r.read().decode("utf-8", "replace")
                return json.loads(b) if b.strip().startswith(("{", "[")) else None
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(pausa * (3 ** i))
        except Exception:
            time.sleep(pausa * (2 ** i))
    return None

def universo():
    ath = {}
    for f in glob.glob("datos/estudios/creadores/ath_*.tsv"):
        for r in csv.DictReader(open(f), delimiter="\t"):
            try: ath[r["token"]] = float(r["mc_max"])
            except (ValueError, TypeError): pass
    pools = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t")}
    base = [t for t in pools if t.endswith("pump") and pools[t].get("creado") and t in ath and (pools[t].get("sym") or "").strip()]
    G = sorted(t for t in base if ath[t] >= 1e6)
    Cpool = sorted(t for t in base if ath[t] < 5e5)
    random.seed(11); C = sorted(random.sample(Cpool, min(len(G), len(Cpool))))
    return [(t, "G") for t in G] + [(t, "C") for t in C], pools, ath

def wiki(sym, dia):
    s = get("https://en.wikipedia.org/w/api.php?action=opensearch&limit=1&namespace=0&format=json&search=" + urllib.parse.quote(sym))
    if not s or len(s) < 2 or not s[1]: return None
    tit = s[1][0]
    a, b = dia - dt.timedelta(days=30), dia + dt.timedelta(days=3)
    v = get("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
            f"{urllib.parse.quote(tit.replace(' ', '_'), safe='')}/daily/{a:%Y%m%d}00/{b:%Y%m%d}00")
    serie = {it["timestamp"][:8]: it["views"] for it in (v or {}).get("items", [])}
    return {"titulo": tit, "vistas": serie}

def gdelt(sym, dia):
    if (dt.date.today() - dia).days > 85: return None  # fuera de la cobertura de la API DOC
    a, b = dia - dt.timedelta(days=14), dia + dt.timedelta(days=2)
    q = urllib.parse.quote(f'"{sym}"')
    d = get(f"https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timelinevolraw&format=json"
            f"&startdatetime={a:%Y%m%d}000000&enddatetime={b:%Y%m%d}235959", pausa=6)
    time.sleep(5.5)
    try:
        return {p["date"][:8]: p["value"] for p in d["timeline"][0]["data"]}
    except Exception:
        return None

def main():
    shard, n = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARDS", "1"))
    U, pools, ath = universo()
    mine = [u for k, u in enumerate(U) if k % n == shard]
    os.makedirs(D, exist_ok=True)
    out = f"{D}/noticias_{shard:02d}.jsonl"
    hechos = {json.loads(l)["token"] for l in open(out)} if os.path.exists(out) else set()
    f = open(out, "a")
    print("universo", len(U), "mío", len(mine), flush=True)
    for k, (t, g) in enumerate(mine):
        if t in hechos: continue
        sym = pools[t]["sym"].strip().lstrip("$")
        dia = dt.datetime.fromtimestamp(float(pools[t]["creado"]) / 1000, dt.timezone.utc).date()
        rec = {"token": t, "g": g, "sym": sym, "dia_pool": str(dia), "mc_max": ath[t], "wiki": wiki(sym, dia), "gdelt": gdelt(sym, dia)}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if k % 10 == 0: f.flush(); print(f"noticias {k}/{len(mine)}", flush=True)
        time.sleep(0.3)
    f.close()

if __name__ == "__main__":
    main()
