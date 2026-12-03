"""Audita contra GT (velas 15 min) el máximo 24 h de los x2 de la sombra: máximo por mecha y por cierre de vela."""
import csv, json, urllib.request, time, os
OUT = "datos/estudios/integral/noentramos_gt.json"
R = json.load(open(OUT)) if os.path.exists(OUT) else {}
rows = [r for r in csv.DictReader(open("datos/estudio_reglas_sombra.tsv"), delimiter="\t") if r["estado"] == "medido" and r["max24_pct"]]
rows.sort(key=lambda r: int(r["ts"])); first = {}
for r in rows: first.setdefault(r["direccion"], r)
for tok, r in first.items():
    if float(r["max24_pct"]) < 100 or tok in R: continue
    ts = int(r["ts"]); net = {"solana": "solana", "bsc": "bsc", "robinhood": "robinhood"}.get(r["cadena"], r["cadena"])
    u = f"https://api.geckoterminal.com/api/v2/networks/{net}/pools/{r['pool']}/ohlcv/minute?aggregate=15&limit=100&currency=usd&token={tok}&before_timestamp={ts+86400}"
    d = None
    for i in range(5):
        try: d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio"}), timeout=20))["data"]["attributes"]["ohlcv_list"]; break
        except Exception as e:
            if "404" in str(e): break
            time.sleep(8 * (i + 1))
    if d:
        v = sorted(c for c in d if ts - 900 <= c[0] <= ts + 86400)
        R[tok] = dict(ts=ts, v=v) if v else None
    else: R[tok] = None
    json.dump(R, open(OUT, "w")); time.sleep(2.5)
print(len(R), sum(1 for v in R.values() if v))
