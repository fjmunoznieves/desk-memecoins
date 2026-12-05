"""Fran 5-dic 12:49 UTC 'prueba de nuevo, debe haber una forma'. Sobre el piso 2 (vistos en 0,1-1M, velas 1 h):
el separador (MC >= 0,27M y liq/MC < 15,5 %) llega a 1M 28-30 % en ambas mitades, pero entrar al verlo pierde porque primero cae >35 %.
Aquí: entrar en el RETROCESO (cierre <= (1-d) x precio al verlo, dentro de W h) o en el REBOTE (tras caer d, cierre >= mínimo x 1,2),
apertura de la vela siguiente; salidas TP / piso (incluye sin piso) / tiempo máx. Costos 6 %, 20 USD, mitades por fecha, sin top3, cartera 100.
Velas > 3x el pico sostenido se ignoran (datos rotos). Paper, solo lectura."""
import numpy as np, itertools
src = open("scripts/solana_supervivencia.py").read(); exec(src[:src.index('pr("\\n3)')])
import os; COST = float(os.environ.get("COST", .06))
GR = {"todos": lambda g: True, "MC>=0,27M y liq/MC<15,5 %": lambda g: g["mc"] >= .27 and g["liqmc"] < .155,
      "liq/MC<15,5 %": lambda g: g["liqmc"] < .155, "MC>=0,27M": lambda g: g["mc"] >= .27}
def entrada(g, modo, d, W):
    ts, c, o = g["ser"]; i = g["i"]; p0 = c[i]; lo = 1e99
    for j in range(i + 1, len(c) - 1):
        if ts[j] - ts[i] > W * 3600: return None
        if c[j] > g["tope"]: continue
        lo = min(lo, c[j])
        if modo == "retroceso" and c[j] <= (1 - d) * p0: return j
        if modo == "rebote" and lo <= (1 - d) * p0 and c[j] >= 1.2 * lo: return j
        if modo == "al verlo": return i
    return None
def salida(g, j, tp, fl, tm):
    ts, c, o = g["ser"]; ent = o[j + 1]
    if not ent or ent <= 0 or ent > g["tope"]: return None
    last = ent
    for k in range(j + 1, len(c)):
        if c[k] > g["tope"]: continue
        p = c[k] / ent; last = c[k]
        if p >= tp: return tp - 1 - COST, ts[j]
        if p <= fl or ts[k] - ts[j + 1] >= tm * 3600:
            nx = o[k + 1] if k + 1 < len(o) and o[k + 1] <= g["tope"] else c[k]
            return min(c[k], nx) / ent - 1 - COST, ts[j]
    return last / ent - 1 - COST, ts[j]
corte = np.median([g["ts"] for g in F])
filas = []
ENT = [("al verlo", 0, 1)] + [(m, d, W) for m in ("retroceso", "rebote") for d in (.2, .35, .5, .65) for W in (24, 72, 168)]
EXI = [(tp, fl, tm) for tp in (1.3, 1.5, 2, 3, 5) for fl in (.65, .5, .3, 0) for tm in (24, 72, 168, 1000)]
for gn, gf in GR.items():
    X = [g for g in F if gf(g)]
    for e in ENT:
        js = {g["tok"] + str(g["ts"]): entrada(g, *e) for g in X}
        for ex in EXI:
            ops = []; vist = set()
            for g in X:
                if g["tok"] in vist: continue  # una operación por token (la 1.ª foto que entra)
                j = js[g["tok"] + str(g["ts"])]
                if j is None: continue
                s = salida(g, j, *ex)
                if s: ops.append((s[1], s[0], g)); vist.add(g["tok"])
            a = [o for o in ops if o[2]["ts"] < corte]; b = [o for o in ops if o[2]["ts"] >= corte]
            if len(a) < 8 or len(b) < 8: continue
            r = sorted(20 * o[1] for o in ops)
            filas.append(dict(gn=gn, e=e, ex=ex, na=len(a), nb=len(b), sa=sum(20 * o[1] for o in a), sb=sum(20 * o[1] for o in b), s3=sum(r[:-3]),
                              pa=100 * np.mean([o[1] > 0 for o in a]), pb=100 * np.mean([o[1] > 0 for o in b]), ops=ops))
out = []; pr = lambda *z: out.append(" ".join(str(y) for y in z))
fe = lambda e: "al verlo" if e[0] == "al verlo" else f"{e[0]} {int(e[1]*100)} % dentro de {e[2]} h"
fx = lambda x: f"TP x{x[0]:g} / {'sin piso' if x[1] == 0 else f'piso {int((x[1]-1)*100)} %'} / máx {x[2]} h"
pr(f"SOLANA PISO 2: ENTRAR EN EL RETROCESO (vistos en 0,1-1M: {len(F)} fotos). Combinaciones con n>=8 por mitad: {len(filas)}")
ab = [f for f in filas if f["sa"] > 0 and f["sb"] > 0]
pr(f"Positivas mitad 1: {sum(f['sa']>0 for f in filas)} | positivas en las dos: {len(ab)} | de esas también sin top3 > 0: {sum(f['s3']>0 for f in ab)}")
pr("\nA) POSITIVAS EN LAS DOS MITADES Y SIN TOP3 (por la peor mitad):")
for f in sorted([f for f in ab if f["s3"] > 0], key=lambda f: -min(f["sa"], f["sb"]))[:30]:
    pr(f"   [{f['gn']}] {fe(f['e'])} + {fx(f['ex'])}: m1 n {f['na']} acierta {f['pa']:.0f} % {f['sa']:+.0f} | m2 n {f['nb']} acierta {f['pb']:.0f} % {f['sb']:+.0f} | sin top3 {f['s3']:+.0f}")
pr("\nB) POR GRUPO Y ENTRADA: mejor salida elegida en mitad 1 -> resultado en mitad 2:")
best = {}
for f in filas:
    k = (f["gn"], f["e"])
    if k not in best or f["sa"] > best[k]["sa"]: best[k] = f
for k, f in sorted(best.items(), key=lambda kv: -kv[1]["sb"])[:25]:
    pr(f"   [{k[0]}] {fe(k[1])} -> {fx(f['ex'])}: m1 {f['sa']:+.0f} ({f['na']}) | m2 {f['sb']:+.0f} ({f['nb']}, acierta {f['pb']:.0f} %) | sin top3 {f['s3']:+.0f}")
open(f"datos/estudios/integral/solana_retroceso{os.environ.get('SUF', '')}.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
