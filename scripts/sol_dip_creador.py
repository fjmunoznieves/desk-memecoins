"""PHVA de la regla externa dip-buyer (id 41, NO: 151 caídas >10 USD en 40 s). Mejora con filtros EXTERNOS, sin afinar con nuestros datos:
F1 (github.com/comedevalk-cyber/agent-trade, 2,3 M lanzamientos pump.fun): creador con >=10 lanzamientos previos y >=90 % de ellos rug -> no entrar.
   Rug de un lanzamiento = a los 120 s el creador tiene <=20 % de su máximo de tokens Y el precio < 50 % del máximo de esos 120 s.
   Historial del creador: desde el 13-dic (calentamiento 13-19 dic), solo lanzamientos ya cerrados (>120 s) antes de la entrada.
F2 (github.com/JacksonDejong111/rugpull-detector): billeteras distintas comprando en el 1.er segundo tras crear (bundle). Solo descriptivo por cuartiles.
Regla dip-buyer idéntica a sol_dip_externo.py. Criterio fijado antes (27-dic 20:45 UTC) para F1 sobre 20-26 dic: neto>0, sin top3>0, >=5/7 días +.
Como 20-26 dic ya se miró sin filtro, la confirmación es en días nuevos (28-30 dic). Salida datos/estudios/phva_sol/dip_creador*"""
import os, glob, gzip, json, math, collections, time
K = 30 * 1.073e9
RAMA = os.environ.get("RAMA", "/tmp/rama_solana")
CAL = ["2026-12-%02d" % d for d in range(13, 20)]
DIAS = os.environ.get("DIAS", ",".join("2026-12-%02d" % d for d in range(20, 27))).split(",")
SAL = os.environ.get("SAL", "datos/estudios/phva_sol"); os.makedirs(SAL, exist_ok=True)
def real(p): return math.sqrt(p * K) - 30 if p > 0 else 0
hist = collections.defaultdict(collections.deque); pend = {}; abiertas = {}; ultimo = {}; cerr = []
nac = {}      # mint -> [t0, creador, bal, peak, pmax, plast, compradores_1s(set)]
cre = collections.defaultdict(lambda: [0, 0])   # creador -> [lanzamientos cerrados, rugs]
cola = collections.deque()  # (t0+120, mint)
def cerrar_lanz(t):
    while cola and cola[0][0] <= t:
        _, m = cola.popleft(); x = nac.get(m)
        if not x or x[7]: continue
        x[7] = True; c = cre[x[1]]; c[0] += 1
        if x[3] > 0 and x[2] <= 0.2 * x[3] and x[5] < 0.5 * x[4]: c[1] += 1
def cerrar(m, p, t, motivo):
    a = abiertas.pop(m); a.update(salida=p, t_sal=t, motivo=motivo); cerr.append(a)
def op(m, t, p, tr, tipo, sol, prueba):
    x = nac.get(m)
    if x and not x[7] and t <= x[0] + 120:
        q = sol / p if p else 0
        if tr == x[1]:
            x[2] += q if tipo == "buy" else -q; x[3] = max(x[3], x[2])
        x[4] = max(x[4], p); x[5] = p
        if tipo == "buy" and t <= x[0] + 1 and tr != x[1]: x[6].add(tr)
    if not prueba: return
    ultimo[m] = (t, p); a = abiertas.get(m)
    if a:
        if a.get("tp_t") is None and p / a["entrada"] * (1 - 0.0125) ** 2 >= 1.05: a["tp_t"] = t
        if a.get("tp_t") is not None and t >= a["tp_t"] + 1: cerrar(m, p, t, "tp"); return
        if t >= a["t_ent"] + 40: cerrar(m, p, t, "40s"); return
        return
    if m in pend:
        if t >= pend[m] + 2:
            ts = pend.pop(m)
            if len(abiertas) < 5 and 50 <= real(p) < 85:
                x = nac.get(m); c = cre[x[1]] if x else [None, None]
                abiertas[m] = dict(mint=m, t_sen=ts, t_ent=t, entrada=p, res=real(p), tp_t=None,
                                   creador=x[1] if x else "", c_n=c[0], c_rug=c[1], bundle=len(x[6]) if x else None)
        return
    h = hist[m]; ref = None
    for (tt, pp) in h:
        if tt <= t - 1.6: ref = pp
        else: break
    h.append((t, p))
    while h and h[0][0] < t - 3: h.popleft()
    if ref and 50 <= real(p) < 85 and p <= 0.90 * ref: pend[m] = t
n = 0; t0 = time.time()
for dia in CAL + DIAS:
    prueba = dia in DIAS
    fs = sorted(glob.glob(f"{RAMA}/solana_min/{dia}/*.jsonl.gz")); print(dia, len(fs), flush=True)
    for f in fs:
        filas = []
        try:
            for l in gzip.open(f, "rt"):
                if '"txType":"create"' in l:
                    try: d = json.loads(l)
                    except Exception: continue
                    m = d.get("mint", "")
                    if m.endswith("pump") and m not in nac and d.get("t"):
                        filas.append((float(d["t"]), 0, m, d.get("traderPublicKey", ""), 0.0, "create"))
                    continue
                if '"txType":"buy"' not in l and '"txType":"sell"' not in l: continue
                try: d = json.loads(l)
                except Exception: continue
                m = str(d.get("mint", ""))
                if d.get("precio") and d.get("t") and m.endswith("pump"):
                    filas.append((float(d["t"]), 1, m, d.get("trader", ""), float(d["precio"]), d["txType"], float(d.get("sol") or 0)))
        except Exception as e: print("error", f, e)
        filas.sort(key=lambda r: (r[0], r[1]))
        for r in filas:
            t = r[0]; cerrar_lanz(t)
            if r[1] == 0:
                if r[2] not in nac:
                    nac[r[2]] = [t, r[3], 0.0, 0.0, 0.0, 0.0, set(), False]; cola.append((t + 120, r[2]))
                continue
            op(r[2], t, r[4], r[3], r[5], r[6], prueba); n += 1
            if prueba and n % 200000 == 0:
                for m in list(abiertas):
                    if t >= abiertas[m]["t_ent"] + 300: cerrar(m, ultimo[m][1], ultimo[m][0], "sin_ops")
    tl = max((v[0] for v in nac.values()), default=0)
    for m in [m for m, v in nac.items() if v[0] < tl - 7200 and v[7] and m not in abiertas]:
        nac.pop(m, None); hist.pop(m, None); ultimo.pop(m, None)
for m in list(abiertas): cerrar(m, ultimo[m][1], ultimo[m][0], "fin")
print("operaciones", n, "creadores", len(cre), "seg", int(time.time() - t0))
def usd(a, f=0.0125): return 20 * (a["salida"] / a["entrada"] * (1 - f) ** 2 - 1)
def f1(a): return a["c_n"] is not None and a["c_n"] >= 10 and a["c_rug"] >= 0.9 * a["c_n"]
with open(f"{SAL}/dip_creador.tsv", "w") as o:
    o.write("dia\tmint\tcreador\tc_lanz\tc_rug\tbundle\tf1_excluye\tmotivo\tusd_f1\n")
    for a in sorted(cerr, key=lambda a: a["t_ent"]):
        a["dia"] = time.strftime("%Y-%m-%d", time.gmtime(a["t_ent"]))
        o.write(f'{a["dia"]}\t{a["mint"]}\t{a["creador"]}\t{a["c_n"]}\t{a["c_rug"]}\t{a["bundle"]}\t{int(f1(a))}\t{a["motivo"]}\t{usd(a):.2f}\n')
L = []
def p(s): L.append(s); print(s)
def bloque(A, nom):
    u = [usd(a) for a in A]; D = collections.defaultdict(float)
    for a in A: D[a["dia"]] += usd(a)
    s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0; dp = sum(1 for d in DIAS if D.get(d, 0) > 0)
    p(f"{nom}: n {len(u)} | ganan {sum(1 for x in u if x>0)} | ganancias {sum(x for x in u if x>0):+.1f} / pérdidas {sum(x for x in u if x<=0):+.1f} | neto {sum(u):+.1f} | sin top3 {s3:+.1f} | días + {dp}/{len(DIAS)}")
    p("   por día: " + " | ".join(f"{d[5:]} {D.get(d,0):+.0f}" for d in DIAS))
    return sum(u), s3, dp
p(f"Dip-buyer + filtros externos | prueba {DIAS[0]}..{DIAS[-1]} | historial de creadores desde {CAL[0]} | costo 1,25 %/lado")
bloque(cerr, "sin filtro")
ex = [a for a in cerr if f1(a)]; qu = [a for a in cerr if not f1(a)]
bloque(ex, "F1 excluidos (creador >=10 lanz y >=90 % rug)")
nn, s3, dp = bloque(qu, "F1 quedan")
p(f"CRITERIO F1 (fijado antes): neto>0, sin top3>0, >=5/7 días + -> {'SÍ (confirmar 28-30 dic)' if nn>0 and s3>0 and dp>=5 else 'NO'}")
B = sorted(a["bundle"] for a in cerr if a["bundle"] is not None)
if B:
    q = [B[int(len(B) * k / 4)] for k in (1, 2, 3)]; p(f"F2 bundle (compradores 1.er segundo) cuartiles {q} — descriptivo")
    for lo, hi, nom in [(-1, q[0], "Q1"), (q[0], q[1], "Q2"), (q[1], q[2], "Q3"), (q[2], 10**9, "Q4")]:
        A = [a for a in cerr if a["bundle"] is not None and lo < a["bundle"] <= hi]
        if A: u = [usd(a) for a in A]; p(f"   {nom} ({lo+1}..{hi}): n {len(u)} neto {sum(u):+.1f} caídas>10 {sum(1 for x in u if x < -10)}")
gr = [a for a in cerr if usd(a) < -10]
p(f"De las {len(gr)} caídas >10 USD: F1 excluye {sum(1 for a in gr if f1(a))}; sin creador conocido {sum(1 for a in gr if not a['creador'])}")
open(f"{SAL}/dip_creador_resumen.txt", "w").write("\n".join(L) + "\n")
