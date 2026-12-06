"""Ficha de cada token Solana que pasó 1M (Fran 6-dic 09:01 UTC): cómo subió (tiempo por tramo, retrocesos, volumen/MC), cómo cayó,
qué se repite entre ellos y en qué se diferenciaban, EN EL MISMO MOMENTO, de los que se veían igual y no llegaron. Estudio aparte, paper.
Fuente: velas de toda la vida de los 605 memes del escaneo que pasaron 0,1M (datos/estudios/solana_hist/vida: 1 min 4 días + 5 min después),
limpieza corregida 6-dic (no borra caídas). Compras/ventas separadas NO existen en velas (solo volumen total)."""
import gzip, json, glob, os, re, statistics as st, collections
import numpy as np
SAL = "datos/estudios/integral/solana_fichas"
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("def leer"):src.index("# suministro")])
SUP = {}
for d in leer("datos/estudios/solana_hist/hora/velas_*.jsonl.gz"):
    for p in d.get("pools") or []:
        vh = p.get("vh") or []
        if p.get("fdv") and vh and vh[-1][4]: SUP.setdefault(d["tok"], p["fdv"] / vh[-1][4]); break
def sup_de(t): return 1e9 if re.search(r"(pump|bonk|moon)$", t) else SUP.get(t)
T = []
for d in leer("datos/estudios/solana_hist/vida/velas_*.jsonl.gz"):
    if not d["pools"] or not re.search(r"(pump|bonk|moon)$", d["tok"]): continue  # solo suministro seguro 1e9 (WLFI 4.505M era suministro mal estimado)
    p = d["pools"][0]; s = serie(d["tok"], "V", p["creado"], (p.get("v") or []) + (p.get("v5") or []), sup=sup_de(d["tok"]))
    if s: s["visto"] = d["visto_ts"]; s["sym"] = d["sym"]; T.append(s)
out = []
def pr(*z): out.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def cruce(s, L):
    m = s["mc"] >= L
    return int(np.argmax(m)) if m.any() else None
def h(a, b): return (b - a) / 3600
def retrocesos(c, umbral=.2):
    n = 0; mx = c[0]; peor = 0; en = False
    for x in c:
        if x > mx: mx = x; en = False
        dd = 1 - x / mx; peor = max(peor, dd)
        if dd >= umbral and not en: n += 1; en = True
    return n, peor
fichas = []
for s in T:
    mc, ts, vo, c = s["mc"], s["ts"], s["vo"], s["c"]
    if mc.max() < 1: continue
    kp = int(np.argmax(mc)); k = {L: cruce(s, L) for L in (0.1, 0.5, 1, 2, 4)}
    k01 = k[0.1] if k[0.1] is not None else 0
    n_r, peor = retrocesos(c[k01:kp + 1])
    def volmc(a, b): return vo[a:b + 1].sum() / (mc[a] * 1e6) if a is not None and b is not None and b > a else float("nan")
    caida = c[kp:]
    t50 = next((h(ts[kp], ts[kp + i]) for i, x in enumerate(caida) if x <= .5 * c[kp]), float("nan"))
    t80 = next((h(ts[kp], ts[kp + i]) for i, x in enumerate(caida) if x <= .2 * c[kp]), float("nan"))
    fichas.append(dict(tok=s["tok"], sym=s["sym"], pico=mc[kp], h_nac_01=h(s["t0"], ts[k01]), h_01_05=h(ts[k01], ts[k[0.5]]) if k[0.5] else float("nan"),
        h_05_1=h(ts[k[0.5]], ts[k[1]]) if k[0.5] and k[1] else float("nan"), h_1_pico=h(ts[k[1]], ts[kp]), h_01_pico=h(ts[k01], ts[kp]),
        retrocesos20=n_r, peor_retroceso=peor, volmc_01_1=volmc(k01, k[1]), volmc_1_pico=volmc(k[1], kp),
        h_caer50=t50, h_caer80=t80, hoy_vs_pico=c[-1] / c[kp], mc_visto=float(np.interp(s["visto"], ts, mc)), visto_antes_1M=s["visto"] < ts[k[1]]))
fichas.sort(key=lambda f: -f["pico"])
os.makedirs(os.path.dirname(SAL), exist_ok=True)
cols = list(fichas[0].keys())
with open(SAL + ".tsv", "w") as f:
    f.write("\t".join(cols) + "\tdexscreener\n")
    for x in fichas: f.write("\t".join(f"{x[c]:.3g}" if isinstance(x[c], float) else str(x[c]) for c in cols) + f"\thttps://dexscreener.com/solana/{x['tok']}\n")
def med(k, F=None): v = [f[k] for f in (F or fichas) if f[k] == f[k]]; return st.median(v) if v else float("nan")
pr(f"FICHAS: {len(fichas)} tokens Solana del escaneo que pasaron 1M (velas de toda la vida; tabla completa en solana_fichas.tsv)")
pr("\n1) CÓMO SUBIERON (medianas)")
pr(f"   nacimiento → 0,1M {med('h_nac_01'):.1f} h | 0,1 → 0,5M {med('h_01_05'):.1f} h | 0,5 → 1M {med('h_05_1'):.1f} h | 1M → pico {med('h_1_pico'):.1f} h | 0,1M → pico {med('h_01_pico'):.1f} h")
pr(f"   retrocesos >= 20 % durante la subida (0,1M → pico): mediana {med('retrocesos20'):.0f} | peor retroceso mediana {100*med('peor_retroceso'):.0f} %")
pr(f"   volumen / MC de 0,1M a 1M: {med('volmc_01_1'):.1f}x | de 1M al pico: {med('volmc_1_pico'):.1f}x")
pr("\n2) CÓMO CAYERON")
pr(f"   del pico a −50 %: mediana {med('h_caer50'):.1f} h | a −80 %: {med('h_caer80'):.1f} h | hoy vs pico: mediana x{med('hoy_vs_pico'):.2f}")
pr(f"   el escaneo lo vio ANTES de 1M: {sum(f['visto_antes_1M'] for f in fichas)} de {len(fichas)} | MC al verlo mediana {med('mc_visto'):.2f}M")
co = [f for f in fichas if f["h_01_pico"] == f["h_01_pico"] and f["h_01_pico"] <= 6]; es = [f for f in fichas if f["h_01_pico"] == f["h_01_pico"] and f["h_01_pico"] > 24]
pr("\n3) DOS FORMAS DE SUBIR")
for nom, F in (("COHETE (0,1M → pico en <= 6 h)", co), ("ESCALERA (> 24 h)", es)):
    if F: pr(f"   {nom}: {len(F)} | retrocesos {med('retrocesos20', F):.0f} | peor retroceso {100*med('peor_retroceso', F):.0f} % | vol/MC 0,1→1M {med('volmc_01_1', F):.1f}x | cae −50 % en {med('h_caer50', F):.1f} h | hoy x{med('hoy_vs_pico', F):.2f}")
# 4) Comparación en el MISMO MOMENTO: al cruzar 0,3M y 0,5M, ganadores (llegan a 1M después) vs los que se veían igual y no
pr("\n4) EN EL MISMO MOMENTO: al cruzar el nivel, los que después llegaron a 1M vs los que no (todos los del escaneo que cruzaron, solo pasado)")
for L in (0.2, 0.3, 0.5):
    G, N = [], []
    for s in T:
        k = cruce(s, L); k01 = cruce(s, 0.1)
        if k is None or k == 0 or k01 is None: continue
        ts, c, vo, mc = s["ts"], s["c"], s["vo"], s["mc"]; t = ts[k]
        f = dict(h_desde_01=h(ts[k01], t), edad=h(s["t0"], t), retro=retrocesos(c[k01:k + 1])[1],
                 vol1h=vo[(ts > t - 3600) & (ts <= t)].sum() / (mc[k] * 1e6), vol6h=vo[(ts > t - 6 * 3600) & (ts <= t)].sum() / (mc[k] * 1e6),
                 sube1h=c[k] / c[max(0, np.searchsorted(ts, t - 3600))] - 1)
        (G if mc[k:].max() >= 1 else N).append(f)
    if len(G) < 5: continue
    pr(f"   {L:g}M | llegan a 1M {len(G)} | no llegan {len(N)} | base {100*len(G)/(len(G)+len(N)):.0f} %")
    for r, nom in (("h_desde_01", "horas desde 0,1M"), ("edad", "edad (h)"), ("retro", "peor retroceso desde 0,1M"), ("vol1h", "volumen 1 h / MC"),
                   ("vol6h", "volumen 6 h / MC"), ("sube1h", "subida última hora")):
        A = [x[r] for x in G]; B = [x[r] for x in N]; q = np.quantile(A + B, [1/3, 2/3])
        tasa = []
        for lo, hi in ((-1e18, q[0]), (q[0], q[1]), (q[1], 1e18)):
            g = sum(lo < x <= hi for x in A); n = sum(lo < x <= hi for x in B); tasa.append(f"{100*g/max(1, g+n):.0f} %")
        pr(f"      {nom}: ganadores {st.median(A):.3g} vs resto {st.median(B):.3g} | % que llega por tercil bajo/medio/alto: {' / '.join(tasa)}")
open(SAL + ".txt", "w").write("\n".join(out) + "\n")
pr("\n5) LOS 15 MÁS GRANDES (pico, horas 0,1M→pico, retrocesos, cae −50 % en)")
for f in fichas[:15]: pr(f"   {f['sym']} | solana | {f['tok']} | pico {f['pico']:.1f}M | {f['h_01_pico']:.1f} h | {f['retrocesos20']} retrocesos (peor {100*f['peor_retroceso']:.0f} %) | −50 % en {f['h_caer50']:.1f} h | hoy x{f['hoy_vs_pico']:.2f}")
open(SAL + ".txt", "w").write("\n".join(out) + "\n")
