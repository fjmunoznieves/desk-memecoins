"""Integral 3-dic (29), estudio 1: puntaje integral con selección AMPLIA y salida que AGUANTA SACUDIDAS. Paper, solo estudio.
Selección: momento de decisión K = 0 / 5 / 10 min; se toma el mejor 25 / 40 / 60 % por el puntaje de puntaje_rejilla.py
(m1 puntuado con validación cruzada en 5 partes; el corte del puntaje se fija en m1 y se aplica igual a m2).
Salida (reglas de sacudida_vs_caida.py, cortes salidos de m1): cuando el cierre cae 20 % desde el máximo (máximo ya >= +10 % de la entrada,
criterio del estudio de sacudidas):
  - VENDE YA si la caída tardó < 3 min, o la peor vela de la caída fue < -18 %, o el volumen/min de la caída >= 1,75 x el de la subida.
  - Si no, ESPERA 5 min: rebote >= 28 % de la caída -> aguanta; rebote < 4,5 % -> vende; en medio: variante "vende" o variante "aguanta".
  - Tras aguantar, el máximo de referencia pasa a ser el mejor cierre de la espera (criterio) y la regla vuelve a correr.
Además: piso -35 / -50 % desde la entrada mientras no haya tocado x1,5; toma de ganancia: ninguna / x2 / mitad en x1,5 y el resto con la regla.
Llenados: ventas por regla al peor entre cierre y apertura siguiente; TP al cierre (y variante conservadora: peor entre cierre y apertura siguiente).
La combinación se elige SOLO con m1 (sin top3) y se juzga una vez en m2. 20 USD por entrada, 6 % de costos, tope 100 USD por mitad (máx 5 abiertas)."""
import runpy, io, contextlib, itertools, collections
import numpy as np
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_auditoria.py")
filas, corte, modelo, KFold, tope = g["filas"], g["corte"], g["modelo"], g["KFold"], g["tope"]
salida_simple = g["salida"]   # TP x2 / piso sin regla de sacudida (puntaje_auditoria.py)
usd = lambda m: 20 * m * 0.94 - 20
D, R_SI, R_NO, VOL, PEOR, MINC = 0.20, 0.282, 0.0447, 1.75, -18.4, 3

def salida(v, ent, p_in, medio, piso, tp, conserv):
    """Devuelve (t_in, t_out, multiplicador, motivo). medio: 'vende'/'aguanta'; tp: None / 2.0 / 'mitad'."""
    n = len(v); mx = p_in; jmx = ent; toco15 = False; mitad = None; j = ent + 1
    fill = lambda k: min(v[k][4], v[k + 1][1] if k + 1 < n else v[k][4]) / p_in
    fin = lambda m: (mitad + m) / 2 if mitad else m
    while j < n:
        c = v[j][4]
        if c >= 1.5 * p_in: toco15 = True
        if tp == 2.0 and c >= 2.0 * p_in: return v[ent][0], v[j][0], (fill(j) if conserv else c / p_in), "TP x2"
        if tp == "mitad" and mitad is None and c >= 1.5 * p_in: mitad = fill(j) if conserv else c / p_in
        if not toco15 and c < (1 - piso) * p_in: return v[ent][0], v[j][0], fill(j), "piso"
        if c > mx: mx = c; jmx = j; j += 1; continue
        if mx >= 1.1 * p_in and c <= (1 - D) * mx:
            caida = v[jmx:j + 1]; sub = v[max(ent, jmx - 30):jmx + 1]
            dur_c = max(j - jmx, 1); dur_s = max(len(sub), 1)
            volr = (sum(x[5] for x in caida) / dur_c) / max(sum(x[5] for x in sub) / dur_s, 1e-9)
            peor = min(((x[4] / x[1] - 1) * 100 for x in caida[1:] if x[1]), default=0)
            if j - jmx < MINC or peor < PEOR or volr >= VOL: return v[ent][0], v[j][0], fin(fill(j)), "caída rápida"
            k_end = min(j + 5, n - 1)
            for k in range(j + 1, k_end + 1):               # durante la espera rige el piso
                if v[k][4] >= 1.5 * p_in: toco15 = True
                if not toco15 and v[k][4] < (1 - piso) * p_in: return v[ent][0], v[k][0], fill(k), "piso"
            if k_end == j: return v[ent][0], v[j][0], fin(fill(j)), "fin 24 h"
            reb = (max(x[4] for x in v[j + 1:k_end + 1]) - c) / (mx - c)
            if reb < R_NO or (reb < R_SI and medio == "vende"): return v[ent][0], v[k_end][0], fin(fill(k_end)), "caída confirmada"
            kb = max(range(j + 1, k_end + 1), key=lambda k: v[k][4])
            mx = v[kb][4]; jmx = kb; j = k_end + 1; continue   # aguanta: nuevo máximo de referencia
        j += 1
    return v[ent][0], v[-1][0], fin(v[-1][4] / p_in), "fin 24 h"

def resumen(L):
    u = sorted((usd(x[2]) for _, x in L), reverse=True)
    if not u: return dict(n=0, u=0, s=0, t=0, g=0)
    return dict(n=len(u), u=sum(u), s=sum(u[3:]), t=tope([(x[0], x[1], usd(x[2])) for _, x in L])[0], g=sum(a > 0 for a in u) / len(u) * 100)

DAT = {}
for K in (0, 5, 10):
    X, Y, INFO = filas(K); keys = list(X[0].keys())
    A = np.array([[np.nan if x[k] is None else float(x[k]) for k in keys] for x in X]); y = np.array(Y, dtype=int)
    m1 = np.array([i["e"]["ts"] < corte for i in INFO]); m2 = ~m1
    i1 = np.where(m1)[0]; s1 = np.zeros(len(i1))
    for tr, te in KFold(5, shuffle=True, random_state=0).split(i1):
        s1[te] = modelo().fit(A[i1[tr]], y[i1[tr]]).predict_proba(A[i1[te]])[:, 1]
    s2 = modelo().fit(A[m1], y[m1]).predict_proba(A[m2])[:, 1]
    DAT[K] = ([INFO[i] for i in i1], s1, [i for i, b in zip(INFO, m2) if b], s2)

FR = (0.25, 0.40, 0.60); MED = ("vende", "aguanta"); PISO = (0.35, 0.50); TP = (None, 2.0, "mitad")
RES = []
for K, fr, med, piso, tp in itertools.product(DAT, FR, MED, PISO, TP):
    I1, s1, I2, s2 = DAT[K]; thr = np.quantile(s1, 1 - fr)
    r = dict(K=K, fr=fr, med=med, piso=piso, tp=tp, thr=thr)
    for cons in (False, True):
        for h, I, S in (("1", I1, s1), ("2", I2, s2)):
            L = [(i, salida(i["v"], i["ent"], i["p_in"], med, piso, tp, cons)) for i, s in zip(I, S) if s >= thr]
            r[("c" if cons else "o") + h] = resumen(L)
            if not cons: r["L" + h] = L
    RES.append(r)
def nom(r):
    t = "sin TP" if r["tp"] is None else ("TP x2" if r["tp"] == 2.0 else "mitad en x1,5")
    return f"a los {r['K']:2d} min | mejor {int(r['fr']*100)} % | zona media {r['med']:7s} | piso -{int(r['piso']*100)} % | {t}"
def f(d): return f"n {d['n']:3d} {d['u']:+6.0f} sin3 {d['s']:+6.0f} tope {d['t']:+5.0f} gana {d['g']:3.0f} %"

out = []; p = out.append
p(f"Combinaciones probadas: {len(RES)} (3 momentos x 3 tamaños x 2 zona media x 2 pisos x 3 tomas de ganancia); cada una con TP al cierre y TP conservador (no es elección).")
p("Elegida SOLO por m1 sin top3 (TP al cierre). Ventas por regla siempre al llenado realista.")
p("\nMejores 10 por m1 sin top3 -> m2 (o = TP al cierre, c = TP conservador):")
ORD = sorted(RES, key=lambda r: -r["o1"]["s"])
for r in ORD[:10]:
    p(f"  {nom(r)}\n     m1 {f(r['o1'])} | m2 {f(r['o2'])} | m2 conservador {r['c2']['u']:+.0f} (sin3 {r['c2']['s']:+.0f})")
pos = [r for r in RES if r["o1"]["s"] > 0 and r["o2"]["s"] > 0]
p(f"\nPositivas sin top3 en m1 Y m2: {len(pos)} de {len(RES)}. Positivas en m1: {sum(r['o1']['s'] > 0 for r in RES)}. Techo en m2 si se eligiera mirando m2 (NO vale): {max(r['o2']['s'] for r in RES):+.0f}")

B = ORD[0]
p(f"\n=== ELEGIDA por m1: {nom(B)} (corte del puntaje {B['thr']:.3f}) ===")
for h in ("1", "2"):
    p(f"  m{h}: {f(B['o'+h])} | conservador {f(B['c'+h])}")
for h in ("1", "2"):
    I = DAT[B["K"]][0] if h == "1" else DAT[B["K"]][2]; L = B["L" + h]
    M = [i for i in I if i["mult0"]]; Mt = [(i, x) for i, x in L if i["mult0"]]
    mot = collections.Counter(x[3] for _, x in Mt)
    cob = sum(usd(x[2]) > 0 for _, x in Mt)
    p(f"  m{h} multiplicadores (x1,5 desde el avistamiento): {len(M)} | tomados {len(Mt)} ({len(Mt)/max(len(M),1)*100:.0f} %) | de los tomados cobran (USD>0) {cob}, pierden {len(Mt)-cob} | motivos {dict(mot)}")
    mot_all = collections.Counter(x[3] for _, x in L)
    p(f"     todos los tomados m{h}: motivos {dict(mot_all)}; precisión (multiplicadores / tomados) {len(Mt)/max(len(L),1)*100:.0f} %")
    for cad in ("solana", "bsc", "robinhood"):
        Lc = [z for z in L if z[0]["e"]["cad"] == cad]
        d = resumen(Lc); p(f"     {cad:9s}: {f(d)}")

# Solo Solana: misma rejilla restringida a Solana, elegida por m1
p("\n=== Solo Solana (misma rejilla, elegida por m1 Solana sin top3) ===")
SOL = []
for r in RES:
    a = resumen([z for z in r["L1"] if z[0]["e"]["cad"] == "solana"]); b = resumen([z for z in r["L2"] if z[0]["e"]["cad"] == "solana"])
    SOL.append((r, a, b))
SOL.sort(key=lambda z: -z[1]["s"])
for r, a, b in SOL[:5]:
    p(f"  {nom(r)}\n     m1 {f(a)} | m2 {f(b)}")
p(f"  Positivas Solana sin top3 en m1 Y m2: {sum(a['s'] > 0 and b['s'] > 0 for _, a, b in SOL)} de {len(SOL)}")

p("\n=== Comparación: misma selección (a los 5 min) con la salida anterior SIN regla de sacudida (TP x2, piso -35 % siempre) ===")
I1, s1, I2, s2 = DAT[5]
for fr in (0.15, 0.25, 0.40, 0.60):
    thr = np.quantile(s1, 1 - fr); cel = []
    for h, I, S in (("m1", I1, s1), ("m2", I2, s2)):
        u = sorted((usd(salida_simple(i["v"], i["ent"], i["p_in"], 2.0, 0.35, False)[2]) for i, s in zip(I, S) if s >= thr), reverse=True)
        cel.append(f"{h} n {len(u)} {sum(u):+.0f} sin3 {sum(u[3:]):+.0f}")
    p(f"  mejor {int(fr*100)} %: " + " | ".join(cel))
p("\n=== Auditoría de la elegida: entradas de m2 que más aportan ===")
for i, x in sorted(B["L2"], key=lambda z: -usd(z[1][2]))[:10]:
    e = i["e"]; dud = " DUDOSO (BSC, MC>5M)" if e["cad"] == "bsc" and e["mc"] > 5e6 else ""
    p(f"  {e.get('sym')} | {e['cad']} | {e['tok']} | MC al verlo {e['mc']/1e3:.0f}k | {x[3]} x{x[2]:.2f} | {usd(x[2]):+.1f} USD{dud}")
open("datos/estudios/integral/puntaje_sacudidas_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
