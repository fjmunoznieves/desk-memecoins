"""29-nov control de medición: de los tokens X seguidos en un archivo de la escucha, cuántos tienen trades y,
para los que no, si GeckoTerminal sí muestra trades en la misma ventana (= falla nuestra)."""
import csv, sys, time, json, urllib.request, collections, datetime as dt
f = sys.argv[1]
X = {}; O = {}; V = {}; T = collections.Counter(); fin = 0
for r in csv.reader(open(f), delimiter="\t"):
    if len(r) < 7: continue
    try: fin = max(fin, float(r[0]))
    except ValueError: pass
    if r[2] == "V_inicio": V.setdefault(r[6], float(r[0]))
    if r[2] == "X_inicio": X.setdefault(r[6], float(r[0])); O.setdefault(r[6], r[5])
    elif r[2] == "trade": T[r[6]] += 1
cero = [k for k in X if T[k] == 0]
por = collections.defaultdict(lambda: [0, 0])
for k in X: por[O[k]][0] += 1; por[O[k]][1] += T[k] > 0
print("por lista [seguidos, con trades]:", dict(sorted(por.items())))
print(f"X seguidos {len(X)}, con trades {len(X) - len(cero)}, sin trades {len(cero)}")
falla = 0; nover = 0
for k in cero[:15]:
    try:
        req = urllib.request.Request(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{k}/trades", headers={"Accept": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=20))["data"]
        ts = [dt.datetime.fromisoformat(x["attributes"]["block_timestamp"].replace("Z", "+00:00")).timestamp() for x in d]
        n = sum(1 for t in ts if X[k] <= t <= fin)
        if n: falla += 1
        print(f"  {k} GT trades en la ventana: {n} (GT trae {len(ts)}, el más viejo {time.strftime('%H:%M', time.gmtime(min(ts))) if ts else '-'})")
    except Exception as e:
        nover += 1; print("  ", k, "GT error", str(e)[:60])
    time.sleep(4)
print(f"CONTROL X: {falla} tokens sin trades nuestros pero con trades en GT (debe ser 0); {nover} no verificables (GT 429)")
# 29-nov: tokens "consenso A ya vendió" seguidos 48 h en silencio (filas V_inicio)
vc = [k for k in V if T[k] == 0]
print(f"CONTROL V: consenso A ya vendió seguidos {len(V)}, con trades {len(V) - len(vc)}, sin trades {len(vc)}", vc[:5])
