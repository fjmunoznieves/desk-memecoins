"""Fran 31-dic: quién compra en las señales papel compradores Solana (compradores de fuera que compran y venden, billeteras
repetidas entre señales = grupo) y precio del pool a 5/10/15/20 min de la entrada. Solo lectura del grabador.
Reusa el cargador de scripts/papel_compradores.py (hasta antes de seriales). Salida datos/estudios/quien/sol_quien.tsv"""
import json, collections, os
src = open("scripts/papel_compradores.py").read()
src = src[:src.index("# 15-dic: serial")]
exec(compile(src, "papel_compradores_cargador", "exec"))
rows = [l.split("\t") for l in open("datos/papel_compradores.tsv").read().splitlines()]
hd = rows[0]; rows = [dict(zip(hd, r)) for r in rows[1:]]
os.makedirs("datos/estudios/quien", exist_ok=True)
pre_sets = {}; out = []
for r in rows:
    m = r["tok"]; te = float(r["tent"]); L = trades(m)
    if not L: out.append((r, None)); continue
    allb = {w for (t, b, w, s, p, ps) in L if b and t < te}
    A = [(t, w, s) for (t, b, w, s, p, ps) in L if b and te - 300 <= t < te]
    cw = collections.Counter()
    for t, w, s in A: cw[w] += s
    tot = sum(cw.values()) or 1; top5 = sum(v for _, v in cw.most_common(5)) / tot
    pre_sets[m] = set(cw)
    post = [(t, b, w, s) for (t, b, w, s, p, ps) in L if te <= t < te + 1200]
    nb = {}
    for t, b, w, s in post:
        if b and w not in allb and w not in nb: nb[w] = t
    sold = {w for (t, b, w, s, p, ps) in L if (not b) and w in nb and t > nb[w]}
    pp = [(t, p) for (t, b, w, s, p, ps) in L if ps == 1 and p]
    pe = next((p for t, p in pp if t >= te), None)
    mins = {}
    for N in (5, 10, 15, 20):
        q = [p for t, p in pp if t <= te + N * 60]
        last = max((t for t, p in pp), default=0)
        mins[N] = (round(q[-1] / pe, 4) if (q and pe) else "") if last >= te + N * 60 else ("fin" if pe else "")
    out.append((r, dict(antes_comp=len(cw), top5=round(top5, 3), post_trades=len(post), nuevos=len(nb), nuevos_vendieron=len(sold),
                        m5=mins[5], m10=mins[10], m15=mins[15], m20=mins[20])))
cnt = collections.Counter(w for s in pre_sets.values() for w in s)
with open("datos/estudios/quien/sol_quien.tsv", "w") as f:
    f.write("tok\ttent\test\tusd\tofi\tantes_comp\ttop5\trepetidas3\tpost_trades\tnuevos\tnuevos_vendieron\tm5\tm10\tm15\tm20\n")
    for r, d in out:
        if d is None: f.write(f"{r['tok']}\t{r['tent']}\t{r['est']}\t{r['usd']}\t{r['ofi']}\tsin_trades\n"); continue
        rep = sum(1 for w in pre_sets[r['tok']] if cnt[w] >= 3) / max(1, len(pre_sets[r['tok']]))
        f.write(f"{r['tok']}\t{r['tent']}\t{r['est']}\t{r['usd']}\t{r['ofi']}\t{d['antes_comp']}\t{d['top5']}\t{round(rep,3)}\t{d['post_trades']}\t{d['nuevos']}\t{d['nuevos_vendieron']}\t{d['m5']}\t{d['m10']}\t{d['m15']}\t{d['m20']}\n")
print("filas", len(out))
