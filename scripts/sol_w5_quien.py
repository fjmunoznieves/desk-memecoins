"""Fran 31-dic: compradores de fuera en W5 Solana (puntaje>=0,20, TP x5/piso -15). Grabador, 5 min antes a 20 min después de verlo."""
import collections
src = open("scripts/papel_compradores.py").read(); src = src[:src.index("# 15-dic: serial")]
exec(compile(src, "cargador", "exec"))
R = [l.split("\t") for l in open("datos/estudios/quien/w5_sol_lista.tsv").read().splitlines()[1:]]
pre = {}; out = []
for tok, ts, usd in R:
    te = float(ts); L = trades(tok) or []
    win = [(t, b, w, s) for (t, b, w, s, p, ps) in L if te - 300 <= t < te + 1200]
    if not win: out.append((tok, ts, usd, None)); continue
    comp = {w for t, b, w, s in win if b}; pre[tok] = comp
    vend = {w for (t, b, w, s, p, ps) in L if not b and w in comp and t > te - 300}
    cw = collections.Counter()
    for t, b, w, s in win:
        if b: cw[w] += s
    tot = sum(cw.values()) or 1
    out.append((tok, ts, usd, dict(comp=len(comp), vend=len(vend), top5=round(sum(v for _, v in cw.most_common(5)) / tot, 3), trades=len(win))))
cnt = collections.Counter(w for s in pre.values() for w in s)
with open("datos/estudios/quien/sol_w5_quien.tsv", "w") as f:
    f.write("token\tts\tusd\tcomp\tfuera\tfuera_vend\ttop5\ttrades\n")
    for tok, ts, usd, d in out:
        if d is None: f.write(f"{tok}\t{ts}\t{usd}\tsin_trades\n"); continue
        fu = {w for w in pre[tok] if cnt[w] < 10}
        L = trades(tok) or []
        fv = {w for (t, b, w, s, p, ps) in L if not b and w in fu}
        f.write(f"{tok}\t{ts}\t{usd}\t{d['comp']}\t{len(fu)}\t{len(fv)}\t{d['top5']}\t{d['trades']}\n")
print("filas", len(out), "con trades", sum(1 for x in out if x[3]))
