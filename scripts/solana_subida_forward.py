"""Solana: cobrar MIENTRAS sube (Fran 6-dic 08:45 UTC: "el estudio se debe enfocar en cómo era el comportamiento mientras iba subiendo;
la mayoría muere y la oportunidad es sacar platica mientras suben"). Estudio aparte, paper, solo lectura.

Fuente: trades del grabador (rama datos-solana-min, logsSubscribe pump.fun): cada compra/venta con billetera, SOL y precio, al segundo.
Solo ve la curva de pump.fun (hasta migrar); al migrar la posición se cierra al último precio de la curva (se cuenta aparte).

MOMENTO DE SUBIDA (criterio): precio >= 1,5x su mínimo de los últimos 5 min y >= 8 trades en el último minuto; 1 momento por token cada 5 min.
ENTRADA: primer trade de OTRO >= 2 s después del momento (latencia), a su precio. Salidas sobre precios de trades reales posteriores:
TP se paga al nivel; piso/trailing/tiempo al precio del trade que lo dispara (sin limpiar: un rug se ve completo). Costos 6 % (y 2 % aparte).
RASGOS (solo pasado, último minuto y 5 min): trades, compradores distintos, nuevos, % compra en SOL, compra más grande / compras, aceleración,
SOL movido, edad, cuánto subió, si el creador ya vendió, avance de la curva (MC en SOL).
MÉTODO de Fran: 1) todo junto → patrón; 2) mitades al azar (1.000 particiones por token) + sin top3; 3) fuera de muestra honesto
(elegir en mitad A, medir en B, 200 veces). Cartera 100 USD (5 x 20) y reinvirtiendo. BASE sin filtro rotulada."""
import glob, gzip, json, os, sys, random, collections, statistics as st, subprocess
import numpy as np
D = os.environ.get("RAMA", "/tmp/rama_solana")
SAL = os.environ.get("SALIDA", "datos/estudios/integral/solana_subida.txt")
COST = float(os.environ.get("COST", .06)); NPART = int(os.environ.get("NPART", 1000))
out = []
def pr(*z): out.append(" ".join(str(y) for y in z)); print(*z, flush=True)
if not os.path.isdir(f"{D}/solana_min"):
    subprocess.run(f"git clone -q --depth 1 --branch datos-solana-min $(git remote get-url origin) {D}", shell=True, check=True)
TR = collections.defaultdict(dict); CRE = {}; MIG = {}
for f in sorted(glob.glob(f"{D}/solana_min/2026-*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            try: e = json.loads(l)
            except ValueError: continue
            ty = e.get("txType"); m = e.get("mint")
            if ty in ("buy", "sell") and e.get("precio") and e.get("sig"): TR[m][e["sig"]] = (e["t"], ty == "buy", e.get("sol") or 0.0, e["precio"], e.get("trader"))
            elif ty == "create": CRE[m] = e.get("traderPublicKey")
            elif ty == "migrate" and e.get("t"): MIG.setdefault(m, e["t"])
    except (EOFError, OSError): pass
pr(f"SOLANA DURANTE LA SUBIDA (trades del grabador): tokens con trades {len(TR)} | con create visto {sum(m in CRE for m in TR)} | migraron {sum(m in MIG for m in TR)}")
pr(f"Momento de subida: precio >= 1,5x mínimo 5 min y >= 8 trades en 60 s (criterio) | entrada 1.er trade >= 2 s después | costos {COST*100:.0f} %")
EV = []; raros = 0
for m, dd in TR.items():
    L = sorted(dd.values())
    if len(L) < 30: continue
    if max(x[3] for x in L) * 1e9 > 450: raros += 1; continue  # auditoría 6-dic: MC > fin de curva (~310-410 SOL al migrar) = precio imposible en la curva
    t = np.array([x[0] for x in L]); p = np.array([x[3] for x in L]); b = np.array([x[1] for x in L]); s = np.array([x[2] for x in L])
    w = [x[4] for x in L]; cre = CRE.get(m); visto = set(); nuevo = np.zeros(len(L), bool)
    for i, x in enumerate(w):
        if x not in visto: nuevo[i] = True; visto.add(x)
    cre_vende = np.array([(not b[i]) and w[i] == cre for i in range(len(L))]).cumsum() > 0 if cre else np.zeros(len(L), bool)
    tmig = MIG.get(m, 1e18); ult = -1e9; j5 = 0; j60 = 0
    for i in range(len(L)):
        if t[i] >= tmig: break
        while t[j5] < t[i] - 300: j5 += 1
        while t[j60] < t[i] - 60: j60 += 1
        if t[i] - ult < 300 or i - j60 + 1 < 8: continue
        mn = p[j5:i + 1].min()
        if p[i] < 1.5 * mn: continue
        k = i + 1
        while k < len(L) and t[k] < t[i] + 2: k += 1
        if k >= len(L) or t[k] >= tmig: continue
        ult = t[i]
        sl = slice(j60, i + 1); bs = s[sl][b[sl]]; ss = s[sl][~b[sl]]
        h30 = (t[sl] > t[i] - 30).sum(); a30 = (t[sl] <= t[i] - 30).sum()
        EV.append(dict(m=m, t=t[i], k=k, T=t, P=p, mig=tmig,
            trades60=i - j60 + 1, compradores60=len({w[q] for q in range(j60, i + 1) if b[q]}), nuevos60=int(nuevo[sl].sum()),
            compra_pct=bs.sum() / max(1e-9, bs.sum() + ss.sum()), ballena=(bs.max() / bs.sum()) if bs.size and bs.sum() > 0 else 1.0,
            acelera=h30 / max(1, a30), sol60=float(s[sl].sum()), edad=(t[i] - t[0]) / 60, subio=p[i] / mn, creador_vendio=float(cre_vende[i]),
            mc_sol=p[i] * 1e9))
pr(f"momentos de subida: {len(EV)} en {len({e['m'] for e in EV})} tokens | tokens fuera por MC imposible (> 450 SOL en la curva): {raros}")
def sal(e, tp=None, fl=None, tr=None, tm=None):
    T, P, k = e["T"], e["P"], e["k"]; en = P[k]; mx = en; t0 = T[k]
    for j in range(k + 1, len(P)):
        if T[j] >= e["mig"]: return P[j - 1] / en - 1 - COST, t0, T[j - 1], "migró"
        x = P[j]
        if tp and x >= tp * en: return tp - 1 - COST, t0, T[j], "tp"
        if fl and x <= fl * en: return x / en - 1 - COST, t0, T[j], "piso"
        if tr and mx >= tr[0] * en and x <= mx * (1 - tr[1]): return x / en - 1 - COST, t0, T[j], "trail"
        if tm and T[j] - t0 >= tm * 60: return x / en - 1 - COST, t0, T[j], "tiempo"
        mx = max(mx, x)
    return P[-1] / en - 1 - COST, t0, T[-1], "fin datos"
DESDE = 1796547600
import time
for cst in (.06, .02):
    COST = cst
    for nom, f in (("BASE sin filtro", lambda e: True), ("trades60>=18 y compra>=82 %", lambda e: e["trades60"] >= 18 and e["compra_pct"] >= 0.82)):
        for per, g in (("estudio (hasta 6-dic 09 UTC)", lambda e: e["t"] < DESDE), ("NUEVO (desde 6-dic 09 UTC)", lambda e: e["t"] >= DESDE)):
            I = [e for e in EV if f(e) and g(e)]
            R = [sal(e, tp=3, fl=.85) for e in I]
            by = collections.defaultdict(float)
            for e, r in zip(I, R): by[e["m"]] += 20 * r[0]
            top = sorted(by, key=lambda q: -by[q])[:3]
            gan = [20*r[0] for r in R if r[0] > 0]; pe = [20*r[0] for r in R if r[0] <= 0]
            Rs = sorted(zip(I, R), key=lambda z: z[0]["t"]); h = len(Rs)//2
            pr(f"costos {cst*100:.0f} % | {nom} | {per} | TP x3/piso -15 | n {len(I)} ({len(by)} tokens) | ganan {len(gan)} {sum(gan):+.0f} / pierden {len(pe)} {sum(pe):+.0f} | neto {sum(gan)+sum(pe):+.0f} | sin top3 {sum(v for q,v in by.items() if q not in top):+.0f} | mitades {sum(20*r[0] for e,r in Rs[:h]):+.0f}/{sum(20*r[0] for e,r in Rs[h:]):+.0f}")
pr("rango fechas momentos:", time.strftime('%m-%d %H:%M', time.gmtime(min(e['t'] for e in EV))), "→", time.strftime('%m-%d %H:%M', time.gmtime(max(e['t'] for e in EV))))
open(SAL, "w").write("\n".join(out) + "\n")
