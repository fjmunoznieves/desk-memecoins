"""Meta (3-dic, Fran OK): nombres de los tokens con pool del estudio de creadores, vía DexScreener (gratis)."""
import csv, json, os, time, urllib.request
OUT = "datos/estudios/meta/nombres.json"
toks = [r["token"] for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t") if r.get("creado")]
nom = json.load(open(OUT)) if os.path.exists(OUT) else {}
falta = [t for t in toks if t not in nom]
print("tokens", len(toks), "faltan", len(falta))
for i in range(0, len(falta), 30):
    lote = falta[i:i+30]
    for k in range(3):
        try:
            req = urllib.request.Request("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(lote), headers={"User-Agent": "desk/1.0"})
            d = json.load(urllib.request.urlopen(req, timeout=20)); break
        except Exception as e:
            print("err", e); time.sleep(5); d = []
    for p in d:
        b = p.get("baseToken", {})
        if b.get("address") in lote and b["address"] not in nom:
            nom[b["address"]] = [b.get("name", ""), b.get("symbol", "")]
    for t in lote: nom.setdefault(t, None)
    if i % 600 == 0:
        json.dump(nom, open(OUT, "w")); print(i, sum(1 for v in nom.values() if v))
    time.sleep(0.25)
json.dump(nom, open(OUT, "w")); print("fin", sum(1 for v in nom.values() if v), "con nombre de", len(nom))
