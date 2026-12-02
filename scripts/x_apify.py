# Estudio X (Fran 2-dic): búsqueda en X vía Apify (actor kaitoeasyapi, pago por tweet) de los tokens >=500k
# y control <500k, de abajo hacia arriba. Solo lectura. Token en secreto APIFY_TOKEN.
# Entrada datos/estudios/x/cola_apify.json ("mintSinPump,AAMMDD"); salida datos/estudios/x/apify.jsonl
import json, os, sys, time, datetime as dt, urllib.request
TOK = os.environ.get("APIFY_TOKEN", "")
ACT = "kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest"
OUT = os.environ.get("OUT") or "datos/estudios/x/apify.jsonl"
COLA = os.environ.get("COLA") or "datos/estudios/x/cola_apify.json"
API = "https://api.apify.com/v2"

def req(url, data=None, timeout=330):
    h = {"Authorization": "Bearer " + TOK, "Content-Type": "application/json"}
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h,
                               method="POST" if data is not None else "GET")
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.loads(f.read().decode())

def uso():
    try:
        d = req(f"{API}/users/me/limits")["data"]
        return round(d["current"]["monthlyUsageUsd"], 4), d["limits"]["maxMonthlyUsageUsd"]
    except Exception as e:
        return str(e), None

def dec(x):
    m, d = x.split(",")
    p = dt.date(2000 + int(d[:2]), int(d[2:4]), int(d[4:6]))
    return m + "pump", str(p - dt.timedelta(days=3)), str(p + dt.timedelta(days=1))

def main():
    desde, hasta = int(os.environ.get("DESDE", "0")), int(os.environ.get("HASTA", "10"))
    lote = int(os.environ.get("LOTE", "10"))
    maxi = int(os.environ.get("MAXITEMS", "60"))
    tope = float(os.environ.get("TOPE_USD", "4.5"))
    cola = json.load(open(COLA))[desde:hasta]
    ceros = os.environ.get("SOLO_CEROS")
    if ceros:  # reintento: solo tokens que salieron con 0 tweets en ese archivo
        z = {json.loads(l)["token"] for l in open(ceros) if json.loads(l)["n"] == 0}
        cola = [x for x in cola if dec(x)[0] in z]
    hechos = set()
    if os.path.exists(OUT):
        hechos = {json.loads(l)["token"] for l in open(OUT)}
    cola = [x for x in cola if dec(x)[0] not in hechos]
    print("token: largo", len(TOK), "prefijo apify_api_", TOK.strip().startswith("apify_api_"), "espacios", TOK != TOK.strip(), flush=True)
    u0 = uso(); print("uso inicial USD", u0, "pendientes", len(cola), flush=True)
    f = open(OUT, "a")
    for i in range(0, len(cola), lote):
        u = uso()
        if isinstance(u[0], float) and u[0] >= tope:
            print("tope de gasto alcanzado", u); break
        L = [dec(x) for x in cola[i:i + lote]]
        terms = [f'"{m}" since:{s} until:{e}' for m, s, e in L]
        try:
            items = req(f"{API}/acts/{ACT}/run-sync-get-dataset-items?timeout=300",
                        {"searchTerms": terms, "maxItems": maxi, "queryType": "Latest"})
        except Exception as e:
            print("fallo lote", i, e, flush=True); time.sleep(20); continue
        if isinstance(items, dict) or not isinstance(items, list):
            print("respuesta rara", str(items)[:200], flush=True); continue
        por = {m: [] for m, _, _ in L}
        for it in items if isinstance(items, list) else []:
            txt = json.dumps(it)
            for m in por:
                if m in txt:
                    a = it.get("author") or {}
                    por[m].append({"h": a.get("userName"), "seg": a.get("followers"), "t": it.get("createdAt"),
                                   "id": it.get("id"), "rt": it.get("retweetCount"), "lk": it.get("likeCount")})
        for m, s, e in L:
            f.write(json.dumps({"token": m, "since": s, "until": e, "n": len(por[m]), "tweets": por[m]}) + "\n")
        f.flush()
        print(f"lote {i}: {len(items) if isinstance(items, list) else items} items, uso {uso()}", flush=True)
    f.close()
    print("uso final USD", uso(), "inicial", u0)

if __name__ == "__main__":
    main()
