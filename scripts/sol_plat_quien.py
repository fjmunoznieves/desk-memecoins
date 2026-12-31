"""Fran 31-dic: qué tenían al verlos los tokens del registro de plataformas (50-200k Solana) que subieron vs los que cayeron.
Variables de los 5 min ANTES de verlos (grabador): compradores, top5, trades/min, % ventas, billeteras repetidas entre tokens,
compradores nuevos (no vistos antes en el token). Resultado = res_tp2_m50 del registro (x20 USD). Solo lectura."""
import collections, os
src = open("scripts/papel_compradores.py").read(); src = src[:src.index("# 15-dic: serial")]
exec(compile(src, "cargador", "exec"))
rows = [l.split("\t") for l in open("datos/plataformas_registro.tsv").read().splitlines()]
hd = rows[0]; rows = [dict(zip(hd, r)) for r in rows[1:]]
rows = [r for r in rows if r.get("estado") in ("medido", "revisar") and r.get("res_tp2_m50")]
os.makedirs("datos/estudios/quien", exist_ok=True)
pre = {}; out = []
for r in rows:
    m = r["token"]; te = float(r["ts"]); L = trades(m)
    A = [(t, b, w, s) for (t, b, w, s, p, ps) in (L or []) if te - 300 <= t < te]
    if not A: out.append((r, None)); continue
    cw = collections.Counter(); ventas = 0
    for t, b, w, s in A:
        if b: cw[w] += s
        else: ventas += 1
    tot = sum(cw.values()) or 1
    antes = {w for (t, b, w, s, p, ps) in L if b and t < te - 300}
    pre[m] = set(cw)
    out.append((r, dict(comp=len(cw), top5=round(sum(v for _, v in cw.most_common(5)) / tot, 3), tpm=round(len(A) / 5, 1),
                        pventas=round(ventas / len(A), 3), nuevos=round(sum(1 for w in cw if w not in antes) / max(1, len(cw)), 3),
                        edad_min=round((te - min(t for (t, b, w, s, p, ps) in L)) / 60, 1))))
cnt = collections.Counter(w for s in pre.values() for w in s)
with open("datos/estudios/quien/sol_plat_quien.tsv", "w") as f:
    f.write("token\tsym\tts\ttramo\tmc\tliq_mc\tusd\tmax_x\tcomp\ttop5\ttpm\tpventas\tnuevos\tedad_min\trepetidas3\n")
    for r, d in out:
        base = f"{r['token']}\t{r['sym']}\t{r['ts']}\t{r['tramo']}\t{r['mc']}\t{r['liq_mc']}\t{round(20*float(r['res_tp2_m50']),2)}\t{r['max_x']}"
        if d is None: f.write(base + "\tsin_trades\n"); continue
        rep = round(sum(1 for w in pre[r['token']] if cnt[w] >= 3) / max(1, len(pre[r['token']])), 3)
        f.write(base + f"\t{d['comp']}\t{d['top5']}\t{d['tpm']}\t{d['pventas']}\t{d['nuevos']}\t{d['edad_min']}\t{rep}\n")
print("filas", len(out), "con trades", sum(1 for _, d in out if d))
