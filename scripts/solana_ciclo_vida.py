"""Ciclo de vida por token (Fran 8-dic 01:26 UTC: "evaluación de comportamiento de cada token a 1, 5, 10, 15 min ... puntos fuertes y
débiles en cada momento de su ciclo de vida ... revisar cada token por separado durante toda su vida"). Estudio DESCRIPTIVO, paper.
Universo SIN sesgo: Z (mig180, muestra al azar 180 días) + M (migraciones del grabador), velas GT 1 min desde la migración, vivos y muertos.
En cada minuto m (1, 5, 10, 15, 30, 60, 120 desde la migración) se miran SOLO datos hasta m: subida, caída desde el máximo, MC, volumen,
vol/MC, velas con trades, velas verdes, aceleración de volumen. Resultados desde m: SOBREVIVE = llega a 0,5M después (y no estaba ya);
MUERE = nunca pasa 0,1M después de m; OPERABLE = entrando en la apertura siguiente, x2 antes de -50 % (6 % costos, 20 USD).
Perfil sobrevivientes vs muertos (medianas) y, por rasgo, quintiles cortados en la 1.ª mitad por fecha y probados en la 2.ª.
Salida: datos/estudios/integral/solana_ciclo_vida.txt"""
import os, sys
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
T = [s for s in T if s["u"] in "ZM"]
MIN = [1, 5, 10, 15, 30, 60, 120, 240, 480, 960, 1440, 2880]
def sim(s, k):
    """Entrada apertura de la vela k+1; TP x2 / piso -50 % en cierres; llenado min(cierre, apertura siguiente); fin de datos = último cierre."""
    o, c = s["o"], s["c"]
    if k + 1 >= len(c): return None
    e = o[k + 1]
    if not e or e <= 0: return None
    for j in range(k + 1, len(c)):
        if c[j] >= 2 * e: return 1 - COST
        if c[j] <= 0.5 * e:
            f = min(c[j], o[j + 1]) if j + 1 < len(c) else c[j]
            return f / e - 1 - COST
    return c[-1] / e - 1 - COST
F = []  # filas (token, minuto, rasgos, resultados)
for s in T:
    ts, c, o, vo, mc = s["ts"], s["c"], s["o"], s["vo"], s["mc"]
    if len(ts) < 3: continue
    t0 = ts[0]; o0 = o[0] if o[0] > 0 else c[0]
    for m in MIN:
        k = int(np.searchsorted(ts, t0 + 60 * m, side="right")) - 1
        if k < 0 or k + 1 >= len(ts): continue
        if ts[-1] < t0 + 60 * m: continue
        w = slice(0, k + 1); mxc = c[w].max(); mc_m = mc[k]
        if mc_m >= 0.5: continue
        fut = mc[k + 1:].max() if k + 1 < len(mc) else 0
        r = {"subida desde migración (x)": c[k] / o0, "caída desde máximo (%)": (c[k] / mxc - 1) * 100,
             "máximo hasta m (x)": mxc / o0, "MC en m (M USD)": mc_m, "volumen acumulado (k USD)": vo[w].sum() / 1e3,
             "vol acumulado / MC": vo[w].sum() / (mc_m * 1e6) if mc_m > 0 else 0,
             "velas con trades / minutos": (k + 1) / max(1, m), "velas verdes (%)": float((c[w] > o[w]).mean()) * 100,
             "vol últimos 5 min / total": vo[(ts >= ts[k] - 300) & (np.arange(len(ts)) <= k)].sum() / max(1e-9, vo[w].sum())}
        F.append(dict(tok=s["tok"], u=s["u"], t0=t0, m=m, r=r, sob=fut >= 0.5, muere=fut < 0.1, usd=sim(s, k)))
toks = {f["tok"] for f in F}
q(f"CICLO DE VIDA SOLANA (sin sesgo: Z mig180 + M grabador) | tokens {len(toks)} (Z {len({f['tok'] for f in F if f['u']=='Z'})}, M {len({f['tok'] for f in F if f['u']=='M'})}) | costos {COST*100:.0f} %")
q("SOBREVIVE = llega a 0,5M después de m | MUERE = no vuelve a pasar 0,1M | OPERABLE = x2 antes de -50 % entrando en m (20 USD)")
fechas = sorted({f["t0"] for f in F}); corte = fechas[len(fechas) // 2]
q(f"Mitades por fecha de migración: 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª")
for m in MIN:
    X = [f for f in F if f["m"] == m]
    if len(X) < 50: continue
    U = [f for f in X if f["usd"] is not None]
    sob = [f for f in X if f["sob"]]; mue = [f for f in X if f["muere"]]
    base_sob = len(sob) / len(X); base_usd = sum(20 * f["usd"] for f in U)
    g = sum(20 * f["usd"] for f in U if f["usd"] > 0); p = sum(20 * f["usd"] for f in U if f["usd"] <= 0)
    q(""); q(f"=== MINUTO {m} | vivos y bajo 0,5M: {len(X)} | sobreviven {len(sob)} ({base_sob*100:.1f} %) | mueren {len(mue)} ({len(mue)/len(X)*100:.0f} %)")
    q(f"    BASE sin filtro, entrar a todos en m: n {len(U)} | x2 antes -50 % {sum(f['usd']>0 for f in U)/max(1,len(U))*100:.0f} % (equilibrio ~39 %) | ganancias {g:+.0f} | pérdidas {p:+.0f} | neto {base_usd:+.0f}")
    q(f"    PERFIL (mediana) {'rasgo':34s} | sobreviven | mueren | resto")
    for nr in X[0]["r"]:
        md = lambda L: f"{np.median([f['r'][nr] for f in L]):.3g}" if L else "-"
        q(f"      {nr:34s} | {md(sob):>10s} | {md(mue):>6s} | {md([f for f in X if not f['sob'] and not f['muere']]):>5s}")
    q(f"    QUINTILES (corte en 1.ª mitad; prueba en 2.ª) — se marca ★ si sobrevive >=1,5x la base en AMBAS mitades y n>=20 en cada una")
    A = [f for f in X if f["t0"] < corte]; B = [f for f in X if f["t0"] >= corte]
    bA = sum(f["sob"] for f in A) / max(1, len(A)); bB = sum(f["sob"] for f in B) / max(1, len(B))
    for nr in X[0]["r"]:
        qs = np.quantile([f["r"][nr] for f in A], [.2, .4, .6, .8])
        lin = []
        for i in range(5):
            lo = -np.inf if i == 0 else qs[i - 1]; hi = np.inf if i == 4 else qs[i]
            a = [f for f in A if lo < f["r"][nr] <= hi]; b = [f for f in B if lo < f["r"][nr] <= hi]
            if not a or not b: continue
            sa = sum(f["sob"] for f in a) / len(a); sb = sum(f["sob"] for f in b) / len(b)
            ua = sum(20 * f["usd"] for f in a if f["usd"] is not None); ub = sum(20 * f["usd"] for f in b if f["usd"] is not None)
            star = "★" if len(a) >= 20 and len(b) >= 20 and bA and bB and sa >= 1.5 * bA and sb >= 1.5 * bB else " "
            lin.append(f"Q{i+1}{star}({lo:.3g}..{hi:.3g}] sob {sa*100:.0f}/{sb*100:.0f} % USD {ua:+.0f}/{ub:+.0f}")
        q(f"      {nr}: " + " | ".join(lin))
    q(f"      (base sobrevive 1.ª/2.ª mitad: {bA*100:.1f} / {bB*100:.1f} %)")

# Combinación de los rasgos que más separan (todos los cortes salen de la 1.ª mitad): subida Q5 + verdes Q5 + vol acumulado/MC Q1-Q2
q(""); q("COMBINACIÓN (subida desde migración >= p80 Y velas verdes >= p80 Y vol acumulado/MC <= p40; cortes de la 1.ª mitad)")
for m in MIN:
    X = [f for f in F if f["m"] == m]
    if len(X) < 50: continue
    A = [f for f in X if f["t0"] < corte]
    c1 = np.quantile([f["r"]["subida desde migración (x)"] for f in A], .8); c2 = np.quantile([f["r"]["velas verdes (%)"] for f in A], .8)
    c3 = np.quantile([f["r"]["vol acumulado / MC"] for f in A], .4)
    Y = [f for f in X if f["r"]["subida desde migración (x)"] >= c1 and f["r"]["velas verdes (%)"] >= c2 and f["r"]["vol acumulado / MC"] <= c3]
    t = []
    for nom, Z in (("1.ª", [f for f in Y if f["t0"] < corte]), ("2.ª", [f for f in Y if f["t0"] >= corte])):
        U = [f for f in Z if f["usd"] is not None]
        g = sum(20 * f["usd"] for f in U if f["usd"] > 0); pp = sum(20 * f["usd"] for f in U if f["usd"] <= 0)
        t.append(f"{nom} n {len(Z)} sob {sum(f['sob'] for f in Z)/max(1,len(Z))*100:.0f} % x2 {sum(f['usd']>0 for f in U)/max(1,len(U))*100:.0f} % gan {g:+.0f} pérd {pp:+.0f} neto {g+pp:+.0f}")
    q(f"   min {m}: " + " || ".join(t))
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/solana_ciclo_vida.txt", "w").write("\n".join(O) + "\n")
