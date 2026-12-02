# Estudio X (Fran 2-dic): búsqueda en X vía twitterapi.io (advanced_search). Solo lectura.
# Clave en secreto TWITTERAPI_KEY. Entrada COLA ("mintSinPump,AAMMDD"); salida OUT jsonl con el mismo formato que apify.jsonl.
import json, os, time, datetime as dt, urllib.request, urllib.parse
KEY = os.environ.get("TWITTERAPI_KEY", "").strip()
API = "https://api.twitterapi.io"
OUT = os.environ.get("OUT") or "datos/estudios/x/twapi.jsonl"
COLA = os.environ.get("COLA") or "datos/estudios/x/cola_apify_recientes.json"

def get(path, params=None):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    r = urllib.request.Request(url, headers={"X-API-Key": KEY, "User-Agent": "desk-estudio"})
    with urllib.request.urlopen(r, timeout=60) as f:
        return json.loads(f.read().decode())

def saldo():
    try:
        d = get("/oapi/my/info")
        return {k: v for k, v in d.items() if "credit" in k.lower() or "balance" in k.lower()} or str(d)[:200]
    except Exception as e:
        return "sin dato: " + str(e)[:120]

def dec(x):
    m, d = x.split(",")
    p = dt.date(2000 + int(d[:2]), int(d[2:4]), int(d[4:6]))
    return m + "pump", str(p - dt.timedelta(days=3)), str(p + dt.timedelta(days=1))

def buscar(m, s, e, maxi):
    q = f'"{m}" since:{s}_00:00:00_UTC until:{e}_00:00:00_UTC'
    out, cur, pag = [], "", 0
    while len(out) < maxi:
        try:
            d = get("/twitter/tweet/advanced_search", {"query": q, "queryType": "Latest", "cursor": cur})
        except urllib.error.HTTPError as ex:
            if ex.code == 429:
                time.sleep(6); continue
            raise
        pag += 1
        for it in d.get("tweets") or []:
            a = it.get("author") or {}
            out.append({"h": a.get("userName"), "seg": a.get("followers"), "t": it.get("createdAt"),
                        "id": it.get("id"), "rt": it.get("retweetCount"), "lk": it.get("likeCount")})
        if not d.get("has_next_page") or not d.get("next_cursor") or not d.get("tweets"):
            break
        cur = d["next_cursor"]
        time.sleep(0.3)
    return out[:maxi], pag

def main():
    desde, hasta = int(os.environ.get("DESDE", "0")), int(os.environ.get("HASTA", "10"))
    maxi = int(os.environ.get("MAXITEMS", "100"))
    cola = json.load(open(COLA))[desde:hasta]
    hechos = set()
    if os.path.exists(OUT):
        hechos = {json.loads(l)["token"] for l in open(OUT)}
    cola = [x for x in cola if dec(x)[0] not in hechos]
    print("clave: largo", len(KEY), flush=True)
    s0 = saldo(); print("saldo inicial", s0, "pendientes", len(cola), flush=True)
    f = open(OUT, "a"); tot = pags = 0
    for x in cola:
        m, s, e = dec(x)
        try:
            tw, pg = buscar(m, s, e, maxi)
        except Exception as ex:
            print("fallo", m, str(ex)[:200], flush=True)
            if "401" in str(ex) or "403" in str(ex) or "402" in str(ex):
                break
            continue
        tot += len(tw); pags += pg
        f.write(json.dumps({"token": m, "since": s, "until": e, "n": len(tw), "tweets": tw}) + "\n"); f.flush()
        print(m[:8], len(tw), "tweets", pg, "pags", flush=True)
    f.close()
    print("total tweets", tot, "paginas", pags, "saldo final", saldo(), "inicial", s0)

if __name__ == "__main__":
    main()
