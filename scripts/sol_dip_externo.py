"""Prueba en papel de una regla EXTERNA (github.com/WhoIsTyfur/makefun-memecoin-backtest-48h, 1 día, 39 tokens, +3,32 SOL).
Regla fijada ANTES de medir (27-dic 19:10 UTC), umbrales del autor sin tocar; días no vistos por él: 20-26 dic (grabador pump.fun).
- Curva pump.fun: reserva real = sqrt(precio*k) - 30, k = 30*1,073e9. Entra si reserva real >= 50 SOL (y < 85, antes de migrar).
- Señal: precio de la operación <= 0,90 x precio de la última operación hecha >= 1,6 s antes (≈4 slots).
- Entrada: precio de la primera operación >= 2 s después de la señal (demora realista nuestra). 20 USD, 1 posición por token, máx 5 abiertas (tope 100).
- Salida: primera operación con precio*(1-f)^2/entrada >= 1,05 (+1 s de demora: precio de la primera op >= 1 s después), o a los 40 s
  (precio de la primera op >= 40 s; si no hay, último precio). Si el token migra o desaparece: último precio de curva.
- Solo mints pump.fun (terminan en 'pump'; la fórmula de reserva es la de su curva). Código probado en 1 hora del 26-dic antes de correr.
- Costo f = 1,25 % por lado (comisión 0,95 % + deslizamiento). También se informa con f = 2,5 %.
- Criterio SÍ (fijado antes): neto > 0, sin top3 > 0, >= 5 de 7 días positivos, con f = 1,25 %; y neto > 0 con f = 2,5 %.
Salida: datos/estudios/phva_sol/dip_externo.tsv y dip_externo_resumen.txt"""
import os, glob, gzip, json, math, collections, time
K = 30 * 1.073e9
RAMA = os.environ.get("RAMA", "/tmp/rama_solana")
DIAS = os.environ.get("DIAS", "2026-12-20,2026-12-21,2026-12-22,2026-12-23,2026-12-24,2026-12-25,2026-12-26").split(",")
SAL = os.environ.get("SAL", "datos/estudios/phva_sol"); os.makedirs(SAL, exist_ok=True)

def real(p): return math.sqrt(p * K) - 30 if p > 0 else 0

hist = collections.defaultdict(collections.deque)  # mint -> deque[(t, p)] últimos ~3 s
pend = {}   # mint -> t_senal (esperando entrada)
abiertas = {}  # mint -> dict
ultimo = {}
cerr = []

def cerrar(m, p, t, motivo):
    a = abiertas.pop(m); a.update(salida=p, t_sal=t, motivo=motivo); cerr.append(a)

def op(m, t, p):
    ultimo[m] = (t, p)
    a = abiertas.get(m)
    if a:
        if a.get("tp_t") is None and p / a["entrada"] * (1 - 0.0125) ** 2 >= 1.05: a["tp_t"] = t
        if a.get("tp_t") is not None and t >= a["tp_t"] + 1: cerrar(m, p, t, "tp"); return
        if t >= a["t_ent"] + 40: cerrar(m, p, t, "40s"); return
        return
    if m in pend:
        if t >= pend[m] + 2:
            ts = pend.pop(m)
            if len(abiertas) < 5 and 50 <= real(p) < 85:
                abiertas[m] = dict(mint=m, t_sen=ts, t_ent=t, entrada=p, res=real(p), tp_t=None)
        return
    h = hist[m]
    ref = None
    for (tt, pp) in h:
        if tt <= t - 1.6: ref = pp
        else: break
    h.append((t, p))
    while h and h[0][0] < t - 3: h.popleft()
    if ref and 50 <= real(p) < 85 and p <= 0.90 * ref: pend[m] = t

def barrer(t):
    for m in list(abiertas):
        a = abiertas[m]
        if t >= a["t_ent"] + 300:  # sin operaciones 5 min: último precio
            cerrar(m, ultimo[m][1], ultimo[m][0], "sin_ops")

n = 0; t0 = time.time()
for dia in DIAS:
    fs = sorted(glob.glob(f"{RAMA}/solana_min/{dia}/*.jsonl.gz"))
    print(dia, len(fs), "archivos", flush=True)
    for f in fs:
        filas = []
        try:
            for l in gzip.open(f, "rt"):
                if '"txType":"buy"' not in l and '"txType":"sell"' not in l: continue
                try: d = json.loads(l)
                except Exception: continue
                if d.get("precio") and d.get("t") and str(d.get("mint","")).endswith("pump"): filas.append((float(d["t"]), d["mint"], float(d["precio"])))
        except Exception as e: print("error", f, e)
        filas.sort()
        for (t, m, p) in filas:
            op(m, t, p); n += 1
            if n % 200000 == 0: barrer(t)
    if len(hist) > 300000:
        tl = max(v[0] for v in ultimo.values())
        for m in [m for m, v in ultimo.items() if v[0] < tl - 3600 and m not in abiertas]:
            hist.pop(m, None); ultimo.pop(m, None)
for m in list(abiertas): cerrar(m, ultimo[m][1], ultimo[m][0], "fin")
print("operaciones", n, "seg", int(time.time() - t0))

def usd(a, f): return 20 * (a["salida"] / a["entrada"] * (1 - f) ** 2 - 1)
with open(f"{SAL}/dip_externo.tsv", "w") as o:
    o.write("dia\tmint\tt_senal\tt_entrada\treserva\tentrada\tsalida\tmotivo\tusd_f1\tusd_f2\n")
    for a in sorted(cerr, key=lambda a: a["t_ent"]):
        a["dia"] = time.strftime("%Y-%m-%d", time.gmtime(a["t_ent"]))
        o.write(f'{a["dia"]}\t{a["mint"]}\t{a["t_sen"]:.2f}\t{a["t_ent"]:.2f}\t{a["res"]:.1f}\t{a["entrada"]:.4g}\t{a["salida"]:.4g}\t{a["motivo"]}\t{usd(a,0.0125):.2f}\t{usd(a,0.025):.2f}\n')
L = []
def p(s): L.append(s); print(s)
def bloque(f, nom):
    u = [usd(a, f) for a in cerr]; g = sum(x for x in u if x > 0); q = sum(x for x in u if x <= 0)
    s3 = sum(sorted(u)[:-3]) if len(u) > 3 else 0
    p(f"{nom}: n {len(u)} | ganan {sum(1 for x in u if x>0)} | ganancias {g:+.1f} / pérdidas {q:+.1f} | neto {sum(u):+.1f} | sin top3 {s3:+.1f}")
    return sum(u), s3
p(f"Regla externa dip-buyer pump.fun (umbrales del autor, fijada antes) | días {DIAS[0]}..{DIAS[-1]}")
n1, s1 = bloque(0.0125, "costo 1,25 %/lado")
n2, _ = bloque(0.025, "costo 2,5 %/lado")
pd = collections.defaultdict(float); cd = collections.Counter()
for a in cerr: pd[a["dia"]] += usd(a, 0.0125); cd[a["dia"]] += 1
for d in sorted(pd): p(f"  {d}: n {cd[d]} neto {pd[d]:+.1f}")
p("  salidas: " + str(collections.Counter(a["motivo"] for a in cerr)))
dpos = sum(1 for d in DIAS if pd.get(d, 0) > 0)
ok = n1 > 0 and s1 > 0 and dpos >= 5 and n2 > 0
p(f"CRITERIO (fijado antes): neto>0, sin top3>0, >=5/7 días +, neto f2,5%>0 -> {'SÍ' if ok else 'NO'} (días + {dpos}/{len(DIAS)})")
open(f"{SAL}/dip_externo_resumen.txt", "w").write("\n".join(L) + "\n")
