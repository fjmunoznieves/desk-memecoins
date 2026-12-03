"""Estudio 3-dic: (1) FACTOR CONSENSO con datos limpios (solo desde 30-nov 00:00 UTC) y (2) TEMPERATURA como semáforo.
Paper, estudio, no regla. No toca billeteras ni opera.
(1) Consenso = 1.ª compra del 2.º operador A distinto (A_compra, dedup por firma, ev_ de ambas escuchas).
    Actividad en (t2, t2+W] con filas 'min' (compradores únicos = unión de listas; SOL comprado). W = 60 y 180 s.
    Resultado SOLO con velas GT (nunca precio_sol): entrada = cierre de la 1.ª vela con inicio >= t2+W (máx 5 min de hueco);
    W = cierre >= x2 antes de cierre <= 0,5x dentro de 24 h; L = al revés; N = ninguno.
(2) Temperatura del día d = volumen pump.fun de d-1 / mediana de los 30 días previos a d-1 (solo datos hasta ayer).
    Cortes del estudio de temperatura (0,88 / 1,10) y corte simple ratio >= 1 (sobre la mediana).
    (a) 1.610 tokens de noentramos_an.py (cob>=20 o muerto; fuera liq_mc<1 o c1>1e5): x2 por cierre y captura
        trail30 (relleno realista min(apertura, cierre, nivel)) y TP x2/SL -50 % por cierre vendiendo en la apertura siguiente.
        20 USD, 6 % costos. (b) universo_decision.json (velas 15 min, sin velas guardadas: solo tasas)."""
import glob, csv, json, collections, datetime as dt, statistics as st, runpy, io, contextlib, os, time
R = "datos/"; OUT = R + "estudios/integral/factor_temp_3dic.txt"
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
CORTE = dt.datetime(2026, 11, 30, tzinfo=dt.UTC).timestamp()
pc = lambda a, n: f"{100*a/n:4.0f} %" if n else "   - "
debil = lambda n: " (pista débil)" if n < 30 else ""

# ---------------- (1) FACTOR CONSENSO ----------------
A = collections.defaultdict(list); MIN = {}; firmas = set(); ncc = 0
for f in sorted(glob.glob(R + "escucha/ev_20261129*.tsv") + glob.glob(R + "escucha/ev_2026113*.tsv") + glob.glob(R + "escucha/ev_202612*.tsv")):
    for l in open(f, errors="replace"):
        c = l.rstrip("\n").split("\t")
        if len(c) < 9: continue
        try: ts = float(c[0])
        except ValueError: continue
        t = c[2]
        if t == "A_compra":
            fi = c[9] if len(c) > 9 else ""
            if fi and fi in firmas: continue
            firmas.add(fi); A[c[6]].append((ts, c[5]))
        elif t == "C_consenso" and ts >= CORTE: ncc += 1
        elif t == "min":
            k = (c[6], int(ts // 60))
            b = set(x for x in c[4].split(",") if x)
            try: s = float(c[8] or 0)
            except ValueError: s = 0
            if k in MIN: MIN[k] = (MIN[k][0], MIN[k][1] | b, max(MIN[k][2], s))
            else: MIN[k] = (ts, b, s)
MINk = collections.defaultdict(list)
for (k, _), v in MIN.items(): MINk[k].append(v)
CONS = {}
for k, ev in A.items():
    first = {}
    for ts, op in sorted(ev): first.setdefault(op, ts)
    if len(first) < 2: continue
    t2 = sorted(first.values())[1]
    if t2 >= CORTE: CONS[k] = t2
V = collections.defaultdict(dict)
for f in sorted(glob.glob(R + "escucha/velas_*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["clave"] in CONS:
            try: V[(r["clave"], r["pool"])][int(r["ts"])] = float(r["c"])
            except (ValueError, TypeError): pass
POOL = collections.defaultdict(list)
for (k, pool), d in V.items(): POOL[k].append(sorted(d.items()))
def resultado(k, te):
    best = None
    for vs in POOL.get(k, []):
        ent = [x for x in vs if x[0] >= te]
        if ent and ent[0][0] - te <= 300 and (best is None or len(ent) > len(best)): best = ent
    if not best: return None
    e0 = best[0][1]
    if e0 <= 0: return None
    for ts, c in best[1:]:
        if ts > best[0][0] + 86400: break
        if c >= 2 * e0: return "W"
        if c <= 0.5 * e0: return "L"
    return "N"
filas = []
for k, t2 in CONS.items():
    for W in (60, 180):
        res = resultado(k, t2 + W)
        if res is None: continue
        mm = [m for m in MINk.get(k, []) if t2 < m[0] <= t2 + W]
        compr = set().union(*[m[1] for m in mm]) if mm else set()
        sol = sum(m[2] for m in mm)
        seguido = any(t2 < m[0] <= t2 + 3600 for m in MINk.get(k, []))
        filas.append(dict(k=k, t2=t2, W=W, res=res, nb=len(compr), sol=sol, seguido=seguido))
p("(1) FACTOR CONSENSO con datos limpios: consensos (2.º operador A) desde 30-nov 00:00 UTC; resultado por velas GT 1 min")
p(f"Consensos desde el corte: {len(CONS)} (filas C_consenso del escucha en el mismo período: {ncc}); con vela GT de entrada: W60 {sum(f['W']==60 for f in filas)}, W180 {sum(f['W']==180 for f in filas)}")
BN = [(0, 0, "0 compradores"), (1, 10, "1-10"), (11, 30, "11-30"), (31, 60, "31-60"), (61, 10**9, ">=61 (frenesí)")]
BS = [(0, 0.15, "<0,15 SOL"), (0.15, 1, "0,15-1"), (1, 5, "1-5"), (5, 20, "5-20"), (20, 1e12, ">=20 SOL")]
for W in (60, 180):
    F = [f for f in filas if f["W"] == W]
    if not F: continue
    med = sorted(f["t2"] for f in F)[len(F) // 2]
    p(f"\n  Ventana {W} s tras el consenso (n {len(F)}; base W {pc(sum(f['res']=='W' for f in F), len(F))}; mitad 2 desde {dt.datetime.fromtimestamp(med, dt.UTC):%d-%b %H:%M} UTC)")
    for nombre, B, key, lo_incl in (("compradores", BN, "nb", True), ("SOL comprado", BS, "sol", False)):
        p(f"   por {nombre}:   grupo | n  W%  L% | m1 n W% | m2 n W%")
        for a, b, lab in B:
            g = [f for f in F if (a <= f[key] <= b if lo_incl else a <= f[key] < b)]
            g1 = [f for f in g if f["t2"] < med]; g2 = [f for f in g if f["t2"] >= med]
            w = lambda s: sum(f["res"] == "W" for f in s)
            p(f"     {lab:15s} | n {len(g):3d} W {pc(w(g), len(g))} L {pc(sum(f['res']=='L' for f in g), len(g))} | m1 n {len(g1):3d} W {pc(w(g1), len(g1))} | m2 n {len(g2):3d} W {pc(w(g2), len(g2))}{debil(len(g))}")
    z = [f for f in F if f["nb"] == 0]
    p(f"   de los 0 compradores: {sum(not f['seguido'] for f in z)} sin ninguna fila 'min' en la 1.ª hora (posible token no seguido, no 'calma'); W en los que sí tenían filas: {pc(sum(f['res']=='W' for f in z if f['seguido']), sum(f['seguido'] for f in z))} (n {sum(f['seguido'] for f in z)})")

# ---------------- (2) TEMPERATURA ----------------
D = R + "estudios/temperatura/"
ser = {dt.datetime.fromtimestamp(int(t), dt.UTC).date(): float(v) for t, v in json.load(open(D + "pumpfun_vol.json"))["totalDataChart"]}
def temp(d):
    y = d - dt.timedelta(days=1)
    if y not in ser: return None
    prev = [ser[y - dt.timedelta(days=k)] for k in range(1, 31) if y - dt.timedelta(days=k) in ser]
    if len(prev) < 20 or st.median(prev) <= 0: return None
    return ser[y] / st.median(prev)
dia = lambda ts: dt.datetime.fromtimestamp(ts, dt.UTC).date()
GR = [("frío <0,88", lambda v: v < 0.88), ("medio 0,88-1,10", lambda v: 0.88 <= v < 1.10), ("caliente >=1,10", lambda v: v >= 1.10),
      ("bajo mediana <1", lambda v: v < 1.0), ("sobre mediana >=1", lambda v: v >= 1.0)]
# (a) noentramos
salida_txt = R + "estudios/integral/noentramos_gt_3dic.txt"
resp = open(salida_txt).read() if os.path.exists(salida_txt) else None
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path("scripts/noentramos_an.py")["T"]
if resp is not None: open(salida_txt, "w").write(resp)   # el script ajeno reescribe su salida: se deja como estaba
n_all = len(T)
T = [e for e in T if (e["cob"] >= 20 or not e["viva"]) and not (e["liq_mc"] is not None and e["liq_mc"] < 1) and not (e["c1"] is not None and e["c1"] > 1e5)]
def trail30(e):
    p0 = e["p0"]; mx = p0
    for c in e["v"]:
        if c[0] < e["t0"]: continue
        o, h, l, cl = c[1:5]; nivel = mx * 0.7
        if l <= nivel: return min(o, cl, nivel) / p0
        mx = max(mx, h)
    return e["v"][-1][4] / p0
def tpsl(e):
    p0 = e["p0"]; v = [c for c in e["v"] if c[0] >= e["t0"]]
    for i, c in enumerate(v):
        if c[4] >= 2 * p0 or c[4] <= 0.5 * p0: return (v[i + 1][1] if i + 1 < len(v) else c[4]) / p0
    return v[-1][4] / p0 if v else 1
usd = lambda m: 20 * m * 0.94 - 20
for e in T: e["temp"] = temp(dia(e["ts"])); e["u_tr"] = usd(trail30(e)); e["u_tp"] = usd(tpsl(e))
corte = sorted(e["ts"] for e in T)[len(T) // 2]
dias_t = collections.Counter(dia(e["ts"]) for e in T)
p(f"\n(2) TEMPERATURA (pump.fun vol de ayer / mediana 30 d previos) como semáforo")
p(f"  (a) noentramos: {len(T)} de {n_all} tokens tras filtro; días {min(dias_t)} a {max(dias_t)} ({len(dias_t)} días); mitad 2 desde {dt.datetime.fromtimestamp(corte, dt.UTC):%d-%b %H:%M} UTC; sin temperatura: {sum(e['temp'] is None for e in T)}")
p("   temperatura por día: " + ", ".join(f"{d:%d-%b} {temp(d):.2f}" if temp(d) else f"{d:%d-%b} -" for d in sorted(dias_t)))
def s3(L, k):
    top = sorted(L, key=lambda e: -e[k])[:3]; ids = {id(e) for e in top}
    return sum(e[k] for e in L if id(e) not in ids)
def blk(lab, L):
    if not L: p(f"   {lab:22s} n 0"); return
    m1 = [e for e in L if e["ts"] < corte]; m2 = [e for e in L if e["ts"] >= corte]
    x2 = lambda s: pc(sum(e["x_cierre"] >= 2 for e in s), len(s))
    p(f"   {lab:22s} n {len(L):4d} días {len(set(dia(e['ts']) for e in L)):2d} | x2 {x2(L)} (m1 {x2(m1)} n {len(m1)}, m2 {x2(m2)} n {len(m2)}) | "
      f"trail30 {sum(e['u_tr'] for e in L):+7.1f} sin top3 {s3(L,'u_tr'):+7.1f} (m1 {sum(e['u_tr'] for e in m1):+6.1f} m2 {sum(e['u_tr'] for e in m2):+6.1f}) | "
      f"TPx2/SL50 {sum(e['u_tp'] for e in L):+7.1f} sin top3 {s3(L,'u_tp'):+7.1f} (m1 {sum(e['u_tp'] for e in m1):+6.1f} m2 {sum(e['u_tp'] for e in m2):+6.1f}) | por token trail30 {sum(e['u_tr'] for e in L)/len(L):+.2f}{debil(len(L))}")
for sub, cond in (("todas las cadenas", lambda e: True), ("solo Solana", lambda e: e["cad"] == "solana")):
    L0 = [e for e in T if cond(e)]
    p(f"  -- {sub}")
    blk("BASE sin filtro", L0)
    for lab, f in GR: blk(lab, [e for e in L0 if e["temp"] is not None and f(e["temp"])])
# (b) universo 15 min
U = json.load(open(R + "estudios/integral/universo_decision.json"))
for u in U: u["temp"] = temp(dia(u["ts"]))
cu = sorted(u["ts"] for u in U)[len(U) // 2]
p(f"\n  (b) universo_decision.json (velas 15 min, hasta 10 d; sin velas guardadas: solo tasas): {len(U)} tokens, mitad 2 desde {dt.datetime.fromtimestamp(cu, dt.UTC):%d-%b}")
def bu(lab, L):
    m1 = [u for u in L if u["ts"] < cu]; m2 = [u for u in L if u["ts"] >= cu]
    x = lambda s: pc(sum(u["x"] >= 2 for u in s), len(s))
    p(f"   {lab:22s} n {len(L):4d} | x2 {x(L)} (m1 {x(m1)} n {len(m1)}, m2 {x(m2)} n {len(m2)}) | -50 % primero {pc(sum(bool(u['muere_antes']) for u in L), len(L))} | 250k+ {pc(sum(u['mcmax'] >= 2.5e5 for u in L), len(L))}{debil(len(L))}")
bu("BASE sin filtro", U)
for lab, f in GR: bu(lab, [u for u in U if u["temp"] is not None and f(u["temp"])])
p("\nAvisos: pocos días (la temperatura es una sola variable por día: los n de tokens no son independientes); cortes 0,88/1,10 tomados del estudio "
  "de temperatura (calculados con todo su historial); pump.fun mide Solana, se aplica también a BSC/Robinhood. Paper, no regla.")
txt = "\n".join(out); print(txt); open(OUT, "w").write(txt + "\n")
