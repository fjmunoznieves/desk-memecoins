"""Fran 31-dic: TP x1,5/1,75/1,8/1,9/2 con piso -25/-50 (6 h) en señales papel compradores Solana. Solo lectura del grabador."""
import json, os
src = open("scripts/papel_compradores.py").read(); src = src[:src.index("# 15-dic: serial")]
exec(compile(src, "cargador", "exec"))
rows = [l.split("\t") for l in open("datos/papel_compradores.tsv").read().splitlines()]
hd = rows[0]; rows = [dict(zip(hd, r)) for r in rows[1:]]
TPS = [1.5, 1.75, 1.8, 1.9, 2.0]; PIS = [0.75, 0.5]
out = open("datos/estudios/quien/sol_tp.tsv", "w")
out.write("tok\ttent\t" + "\t".join(f"tp{t}_p{p}" for p in PIS for t in TPS) + "\n")
for r in rows:
    te = float(r["tent"]); L = [(t, p) for (t, b, w, s, p, ps) in trades(r["tok"]) if ps == 1 and p and t >= te and t <= te + 6 * 3600]
    if not L: continue
    pe = L[0][1]; res = []
    for p_ in PIS:
        for tp in TPS:
            m = None
            for t, p in L:
                x = p / pe
                if x >= tp: m = tp; break
                if x <= p_: m = x; break
            if m is None: m = L[-1][1] / pe
            res.append(round(m, 4))
    out.write(f"{r['tok']}\t{te}\t" + "\t".join(map(str, res)) + "\n")
print("listo")
