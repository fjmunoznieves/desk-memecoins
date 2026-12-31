"""Fran 31-dic: faucet/MM/SOCK vs resto del registro de plataformas. Trades con billetera del vigilante en vivo (vig_vivo, GT),
5 min ANTES de que el registro viera el token. Solo lectura. Salida datos/estudios/quien/plat_vig.tsv"""
import csv, gzip, json, glob, collections, datetime as D
R = [r for r in csv.DictReader(open("datos/plataformas_registro.tsv"), delimiter="\t") if r["estado"] in ("medido", "revisar") and r["res_tp2_m50"]]
toks = {r["token"] for r in R}
T = collections.defaultdict(list)
for f in sorted(glob.glob("vig/vig_vivo/*_trades.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            d = json.loads(l)
            if d.get("tok") in toks:
                t = D.datetime.fromisoformat(d["t"].replace("Z", "+00:00")).timestamp() if isinstance(d["t"], str) else float(d["t"])
                T[d["tok"]].append((t, d.get("w"), d.get("tipo") or d.get("k") or d.get("kind"), float(d.get("usd") or 0), d.get("sig") or ""))
    except Exception as e: print("err", f, e)
print("ejemplo", next(iter(T.values()))[:2] if T else None)
pre = {}; rows = []
for r in R:
    te = float(r["ts"]); L = sorted(set(T.get(r["token"], [])))
    A = [x for x in L if te - 300 <= x[0] < te]
    if not A: rows.append((r, None)); continue
    buys = [x for x in A if str(x[2]).lower() in ("buy", "b", "compra")]
    cw = collections.Counter()
    for x in buys: cw[x[1]] += x[3]
    tot = sum(cw.values()) or 1; pre[r["token"]] = set(cw)
    rows.append((r, dict(trades=len(A), comp=len(cw), vend=len({x[1] for x in A if x not in buys}), pventas=round(1 - len(buys) / len(A), 3),
                         top5=round(sum(v for _, v in cw.most_common(5)) / tot, 3), usd5=round(sum(x[3] for x in buys), 1),
                         ticket=round(sum(x[3] for x in buys) / max(1, len(buys)), 1))))
cnt = collections.Counter(w for s in pre.values() for w in s)
with open("datos/estudios/quien/plat_vig.tsv", "w") as f:
    f.write("token\tsym\tts\tmc\tliq_mc\tusd\tmax_x\ttrades\tcomp\tvend\tpventas\ttop5\tusd5\tticket\trep10\n")
    for r, d in rows:
        b = f"{r['token']}\t{r['sym']}\t{r['ts']}\t{r['mc']}\t{r['liq_mc']}\t{round(20*float(r['res_tp2_m50']),2)}\t{r['max_x']}"
        if d is None: f.write(b + "\tsin_trades\n"); continue
        rep = round(sum(1 for w in pre[r["token"]] if cnt[w] >= 10) / max(1, len(pre[r["token"]])), 3)
        f.write(b + f"\t{d['trades']}\t{d['comp']}\t{d['vend']}\t{d['pventas']}\t{d['top5']}\t{d['usd5']}\t{d['ticket']}\t{rep}\n")
print("filas", len(rows), "con trades", sum(1 for _, d in rows if d))
