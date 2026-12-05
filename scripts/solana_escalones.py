"""Fran 5-dic 12:16 UTC: ruta de cada token ganador por escalones de MC (0,1 / 0,2 / 0,3 / 0,5 / 0,8 / 1 / 2 / 3 / 5 / 10M):
cómo se comportaba al llegar a cada uno; comparar contra los que llegaron al mismo escalón y NO siguieron; probar salidas x1,3 / x1,5 / x2.
Usa el cargador de solana_grupos_mc.py (velas 1 h de toda la vida, sin falsos, memes nacidos en la ventana).
Rasgos al cruzar el escalón usan SOLO velas hasta ese cruce. Entrada = apertura de la vela siguiente. Salidas en cierre horario,
llenado min(cierre, próxima apertura) en el piso, costos 6 %. Paper, solo lectura."""
import collections, statistics as st
src = open("scripts/solana_grupos_mc.py").read()
exec(src[:src.index("out = []")])
VIEJO = 400
V = [t for t in T if not t["falso"] and t["edad"] is not None and t["edad"] <= VIEJO]
H = [0.1, 0.2, 0.3, 0.5, 0.8, 1, 2, 3, 5, 10]
COST = 0.06
def salida(v, i, tp, piso, maxh=24 * 7):
    """entra a la apertura de la vela i+1; devuelve retorno neto"""
    if i + 1 >= len(v): return None
    ent = v[i + 1][1]
    if not ent or ent <= 0: return None
    for j in range(i + 1, len(v)):
        if v[j][0] - v[i + 1][0] > maxh * 3600: return v[j - 1][4] / ent - 1 - COST
        c = v[j][4]
        if c >= tp * ent: return tp - 1 - COST
        if c <= piso * ent:
            nx = v[j + 1][1] if j + 1 < len(v) else c
            return min(c, nx) / ent - 1 - COST
    return v[-1][4] / ent - 1 - COST
E = []  # un registro por (token, escalón cruzado)
for t in V:
    v, sup = t["v"], t["sup"]; mc = [c[4] * sup / 1e6 for c in v]
    prev_i = None; prev_m = None
    for M in H:
        # cruce CONFIRMADO: dos cierres horarios seguidos >= M y volumen de esas 2 velas >= 0,5 % de M (criterio, saca mechas falsas);
        # se sabe al cierre de la 2.a vela (i), se entra a la apertura de la siguiente
        i = next((k for k in range(1, len(mc)) if min(mc[k - 1], mc[k]) >= M and v[k - 1][5] + v[k][5] >= 0.005 * M * 1e6), None)
        if i is None: break
        if i == 1 and mc[0] >= M: prev_i, prev_m = i, M; continue  # nació arriba de ese escalón: no hay cruce que medir
        vol = lambda a, b: sum(c[5] for c in v[max(0, a):max(0, b)])
        r = dict(tok=t["tok"], sym=t["sym"], M=M, ts=v[i][0], edad=(v[i][0] - v[0][0]) / 3600,
                 h_prev=((v[i][0] - v[prev_i][0]) / 3600 if prev_i is not None else None),
                 vol1=v[i][5], rot=v[i][5] / (M * 1e6),
                 acel=(vol(i - 2, i + 1) / vol(i - 5, i - 2)) if vol(i - 5, i - 2) > 0 else None,
                 sub1=mc[i] / mc[i - 1] - 1, verdes6=sum(1 for c in v[max(0, i - 5):i + 1] if c[4] >= c[1]),
                 ret_prev=1 - min(mc[prev_i:i + 1]) / max(mc[prev_i:i + 1]) if prev_i is not None else None,
                 mcmax=t["mcmax"], visto=v[i][0] >= t["vt"])
        nxt = H[H.index(M) + 1] if M != H[-1] else None
        r["sigue"] = bool(nxt) and any(m >= nxt for m in mc[i + 1:])
        r["x15"] = salida(v, i, 1.5, .65); r["x13"] = salida(v, i, 1.3, .75); r["x2"] = salida(v, i, 2, .65)
        E.append(r); prev_i, prev_m = i, M
out = []; pr = lambda *a: out.append(" ".join(str(x) for x in a))
pr("SOLANA ESCALONES (Fran 5-dic): ruta de cada token por escalones de MC, velas 1 h, memes de la ventana sin falsos")
pr(f"Tokens {len(V)} | cruces de escalón medidos {len(E)}")
fmt = lambda x, d=0: "-" if x is None else f"{x:.{d}f}"
pr("\n1) RUTA DE CADA TOKEN QUE PASÓ 1M (cada escalón: horas de vida | horas desde el escalón anterior | volumen de la vela USD | subida de la última hora | velas verdes de 6 | retroceso dentro del tramo)")
por = collections.defaultdict(list)
for r in E: por[r["tok"]].append(r)
for t in sorted([t for t in V if t["mcmax"] >= 1], key=lambda t: -t["mcmax"]):
    pr(f"\n {t['sym']} | solana | {t['tok']} | MC máx {t['mcmax']:.1f}M | https://dexscreener.com/solana/{t['tok']}")
    for r in por[t["tok"]]:
        pr(f"   {r['M']:g}M: {r['edad']:.0f} h de vida | +{fmt(r['h_prev'])} h | vol {r['vol1']/1e3:.0f}k | última hora {r['sub1']*100:+.0f} % | verdes {r['verdes6']}/6 | retroceso {fmt((r['ret_prev'] or 0)*100)} %")
pr("\n2) EN CADA ESCALÓN: ¿qué tenían los que SIGUIERON al siguiente vs los que se QUEDARON? (medianas; solo lo visible al cruzar)")
pr("   escalón | n | % sigue | horas de vida sigue/queda | h desde escalón anterior | vol vela k | subida 1 h % | verdes6 | retroceso del tramo %")
for M in H[:-1]:
    X = [r for r in E if r["M"] == M]
    if len(X) < 10: continue
    S = [r for r in X if r["sigue"]]; Q = [r for r in X if not r["sigue"]]
    m = lambda Y, k, f=1: fmt((med([r[k] for r in Y]) or 0) * f if med([r[k] for r in Y]) is not None else None)
    pr(f"   {M:g}M | {len(X)} | {100*len(S)/len(X):.0f} % | {m(S,'edad')}/{m(Q,'edad')} | {m(S,'h_prev')}/{m(Q,'h_prev')} | {m(S,'vol1',1e-3)}/{m(Q,'vol1',1e-3)} | "
       f"{m(S,'sub1',100)}/{m(Q,'sub1',100)} | {m(S,'verdes6')}/{m(Q,'verdes6')} | {m(S,'ret_prev',100)}/{m(Q,'ret_prev',100)}")
def bloque(X, k, nm):
    """terciles del rasgo; % sigue y resultado x1,5 en cada mitad (por fecha del cruce)"""
    vals = sorted(r[k] for r in X if r[k] is not None)
    if len(vals) < 45: return None
    q1, q2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
    X = sorted(X, key=lambda r: r["ts"]); h = len(X) // 2; res = []
    for lo, hi, tn in ((-1e18, q1, "bajo"), (q1, q2, "medio"), (q2, 1e18, "alto")):
        fila = []
        for Y in (X[:h], X[h:]):
            Z = [r for r in Y if r[k] is not None and lo <= r[k] < hi and r["x15"] is not None]
            fila.append((len(Z), 100 * sum(r["x15"] > 0 for r in Z) / max(1, len(Z)), sum(20 * r["x15"] for r in Z)))
        res.append((tn, fila))
    return (q1, q2), res
pr("\n3) SALIR EN x1,5 (piso -35 %) AL CRUZAR CADA ESCALÓN: equilibrio con costos 6 % = 48 % de aciertos")
pr("   escalón | n | aciertan x1,5 | 20 USD c/u x1,5 | x1,3 (piso -25 %) aciertan / USD | x2 aciertan / USD | mitad1 / mitad2 x1,5 | sin top3 x1,5")
for M in H[:-1]:
    X = sorted([r for r in E if r["M"] == M and r["x15"] is not None], key=lambda r: r["ts"])
    if len(X) < 10: continue
    h = len(X) // 2; s = lambda Y, k: sum(20 * r[k] for r in Y if r[k] is not None)
    ac = lambda k: 100 * sum(r[k] is not None and r[k] > 0 for r in X) / len(X)
    s3 = sum(sorted(20 * r["x15"] for r in X)[:-3])
    pr(f"   {M:g}M | {len(X)} | {ac('x15'):.0f} % | {s(X,'x15'):+.0f} | {ac('x13'):.0f} % / {s(X,'x13'):+.0f} | {ac('x2'):.0f} % / {s(X,'x2'):+.0f} | {s(X[:h],'x15'):+.0f} / {s(X[h:],'x15'):+.0f} | {s3:+.0f}")
pr("\n3b) MISMO x1,5 PERO SOLO CRUCES DESPUÉS DE QUE EL ESCANEO YA LO HABÍA VISTO (sin sesgo de supervivencia):")
for M in H[:-1]:
    X = sorted([r for r in E if r["M"] == M and r["x15"] is not None and r["visto"]], key=lambda r: r["ts"])
    if len(X) < 10: pr(f"   {M:g}M | n {len(X)} (pocos)"); continue
    h = len(X) // 2; s = lambda Y, k: sum(20 * r[k] for r in Y if r[k] is not None)
    pr(f"   {M:g}M | n {len(X)} | aciertan x1,5 {100*sum(r['x15']>0 for r in X)/len(X):.0f} % | {s(X,'x15'):+.0f} USD (mitad1 {s(X[:h],'x15'):+.0f} / mitad2 {s(X[h:],'x15'):+.0f}) | x1,3 {100*sum(r['x13']>0 for r in X)/len(X):.0f} % {s(X,'x13'):+.0f}")
pr("\n4) ¿ALGÚN RASGO AL CRUZAR LLEVA x1,5 SOBRE 48 % EN LAS DOS MITADES? (terciles por escalón; n | % acierto | USD por mitad)")
buenos = []
for M in H[:-1]:
    X = [r for r in E if r["M"] == M]
    for k, nm in (("edad", "horas de vida"), ("h_prev", "horas desde escalón anterior"), ("vol1", "volumen vela"), ("rot", "rotación vol/MC"),
                  ("acel", "aceleración volumen 3 h"), ("sub1", "subida última hora"), ("verdes6", "verdes de 6"), ("ret_prev", "retroceso del tramo")):
        b = bloque(X, k, nm)
        if not b: continue
        (q1, q2), res = b
        for tn, fila in res:
            if fila[0][0] >= 8 and fila[1][0] >= 8 and min(fila[0][1], fila[1][1]) >= 48:
                buenos.append(f"   {M:g}M {nm} {tn} [{q1:.3g}/{q2:.3g}]: mitad1 n {fila[0][0]} {fila[0][1]:.0f} % {fila[0][2]:+.0f} USD | mitad2 n {fila[1][0]} {fila[1][1]:.0f} % {fila[1][2]:+.0f} USD")
pr("\n".join(buenos) if buenos else "   ninguno")
open("datos/estudios/integral/solana_escalones.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
