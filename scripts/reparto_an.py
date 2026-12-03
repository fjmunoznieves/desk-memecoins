"""Integral 3-dic: ¿el REPARTO (holders, top10, top1, insiders, creador; RugCheck) y el nº de holders AL VERLOS separan a los
tokens que luego hacen x2 de los que no? Cruce nunca hecho de reparto_compra_*.tsv / meta_tokens.tsv / universo_escaneos.tsv
con resultados en velas GT.
Sin mirar al futuro: cada fila usa solo su propio dato (hora de la foto RugCheck t_foto, consulta_ts de meta, ts del escaneo).
Entrada de referencia = CIERRE de la primera vela que abre en/tras ese momento (vela 1 min; 15 min solo si no hay de 1 min).
W = x2 por cierre antes de -50 % por cierre, dentro de 24 h. Válido si hay >= 6 h de velas tras la entrada o ya murió
(serie cortada con último cierre <= 0,6x). Excluidos: liq/MC < 1 %, c1 > 100.000 %, máximo > x200, velas aisladas absurdas.
Umbrales = terciles de la MITAD 1 (fechas viejas); se juzga en la mitad 2. n < 30 = pista débil.
Captura (solo velas 1 min): entrada cierre minuto siguiente; trail30 relleno real min(open,close,nivel); TP x2 / SL -50 % por
cierre vendiendo a la apertura siguiente. 20 USD, 6 % costos. Paper, solo estudio: no opera, no toca billeteras."""
import csv, glob, gzip, json, collections, os

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
num = lambda v: float(v) if v not in ("", None, "None") else None
out = []; P = lambda *a: out.append(" ".join(str(x) for x in a))

# ---------------- velas
V1 = collections.defaultdict(dict)    # mint -> {ts: [t,o,h,l,c,vol]}
V15 = {}
pool2mint = {}
for f in sorted(glob.glob("datos/escucha/ev_*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r.get("tipo") == "X_inicio" and "mint=" in (r.get("firma") or ""):
            m = r["firma"].split("mint=")[1].split(";")[0]
            if m: pool2mint[r["clave"]] = m
META = {}
for r in csv.DictReader(open("datos/escucha/meta_tokens.tsv"), delimiter="\t"):
    META.setdefault(r["clave"], r)
    for pp in (r.get("pools") or "").split(";"):
        x = pp.split("|")
        if len(x) >= 2 and x[1]: pool2mint.setdefault(x[1], r["clave"])
def poner(mint, c):
    d = V1[mint]; t = int(c[0])
    if t not in d or c[5] > d[t][5]: d[t] = [t] + [float(x) for x in c[1:6]]
for f in sorted(glob.glob("datos/escucha/velas_*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        try: c = [int(r["ts"]), float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r["vol_usd"] or 0)]
        except (ValueError, TypeError): continue
        k = r["clave"]
        mint = k if (r["dex"] in ("pf", "cA") or k.endswith("pump")) else pool2mint.get(k) or pool2mint.get(r["pool"]) or k
        poner(mint, c)
for f in sorted(glob.glob("datos/estudios/noentramos/velas_*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            d = json.loads(l)
            for c in d["v"]: poner(d["tok"], c)
    except EOFError: pass
for f in sorted(glob.glob("datos/estudios/universo/velas15_*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            d = json.loads(l)
            if len(d["v"]) > len(V15.get(d["tok"], [])): V15[d["tok"]] = [[int(c[0])] + [float(x) for x in c[1:6]] for c in d["v"]]
    except (EOFError, OSError): pass
def limpiar(v):
    lim = []
    for i, c in enumerate(v):
        if i and i + 1 < len(v) and c[4] > 10 * v[i - 1][4] and v[i + 1][4] < 0.2 * c[4]: continue
        if i and i + 1 == len(v) and c[4] > 10 * v[i - 1][4]: continue
        if i and i + 1 < len(v) and c[4] < 0.1 * v[i - 1][4] and v[i + 1][4] > 5 * c[4]: continue
        lim.append(c)
    return lim
SER1 = {}
def serie(mint, T):
    if mint in V1:
        if mint not in SER1: SER1[mint] = limpiar(sorted(V1[mint].values()))
        v = SER1[mint]; paso = 60
        if any(c[0] >= T for c in v): return v, paso, "1m"
    if mint in V15: return limpiar(V15[mint]), 900, "15m"
    return None, None, None
def resultado(mint, T):
    """-> dict(W, t_in, p_in, v, res) o None / motivo"""
    v, paso, fuente = serie(mint, T)
    if not v: return "sin velas"
    post = [c for c in v if c[0] >= T and c[0] < T + 24 * 3600 + paso]
    if not post or post[0][0] - T > 7200: return "sin velas cerca"
    t_in, p_in = post[0][0] + paso, post[0][4]
    if p_in <= 0: return "sin velas"
    resto = [c for c in post[1:] if c[0] < t_in + 24 * 3600]
    if resto and max(c[4] for c in resto) / p_in > 200: return "absurdo x200"
    for c in resto:
        if c[4] >= 2 * p_in: return dict(W=1, t_in=t_in, p_in=p_in, v=post, fu=fuente, res="x2")
        if c[4] <= 0.5 * p_in: return dict(W=0, t_in=t_in, p_in=p_in, v=post, fu=fuente, res="-50")
    cob = ((resto[-1][0] if resto else post[0][0]) - post[0][0]) / 3600
    if cob >= 6: return dict(W=0, t_in=t_in, p_in=p_in, v=post, fu=fuente, res="nada")
    last = resto[-1][4] if resto else p_in
    if last <= 0.6 * p_in: return dict(W=0, t_in=t_in, p_in=p_in, v=post, fu=fuente, res="muerto")
    return "incompleto (<6 h viva)"

# ---------------- origen A / X de cada foto de reparto
Xt = collections.defaultdict(list)
for f in sorted(glob.glob("datos/escucha/ev_*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r.get("tipo") == "X_inicio" and "mint=" in (r.get("firma") or ""):
            Xt[r["firma"].split("mint=")[1].split(";")[0]].append(float(r["recv_ts"]))

def construir(nombre, filas):
    """filas: lista de (mint, T, feats dict, extra dict) -> lista de eventos válidos"""
    E = []; mot = collections.Counter()
    for mint, T, fe, ex in filas:
        r = resultado(mint, T)
        if isinstance(r, str): mot[r] += 1; continue
        liq = ex.get("liq"); mc = ex.get("mc") or (r["p_in"] * 1e9 if mint.endswith("pump") else None)
        if liq is not None and mc and liq / mc * 100 < 1: mot["liq/MC<1 %"] += 1; continue
        if ex.get("c1") is not None and ex["c1"] > 1e5: mot["c1>100000 %"] += 1; continue
        E.append(dict(tok=mint, ts=T, f=fe, **ex, **r))
    P(f"[{nombre}] filas {len(filas)} | válidas {len(E)} (velas 1m {sum(e['fu']=='1m' for e in E)}, 15m {sum(e['fu']=='15m' for e in E)}) | "
      f"fuera: " + ", ".join(f"{k} {v}" for k, v in mot.most_common()))
    if E:
        P(f"   resultados: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(e['res'] for e in E).most_common()))
    return E

def wpct(L): return (sum(e["W"] for e in L) / len(L) * 100) if L else 0
def fmt(L): return f"n {len(L):3d} W {wpct(L):3.0f}%" + ("*" if len(L) < 30 else " ")
CANDS = []
def terciles(nombre, E, feats):
    if len(E) < 20: P(f"  {nombre}: muy pocos ({len(E)})"); return
    corte = sorted(e["ts"] for e in E)[len(E) // 2]
    M1 = [e for e in E if e["ts"] < corte]; M2 = [e for e in E if e["ts"] >= corte]
    P(f"  {nombre} BASE sin filtro: total {fmt(E)} | m1 {fmt(M1)} | m2 {fmt(M2)}   (* = pista débil, n<30)")
    for k in feats:
        X = sorted(e["f"][k] for e in M1 if e["f"].get(k) is not None)
        if len(X) < 15: continue
        q1, q2 = X[len(X) // 3], X[2 * len(X) // 3]
        if q1 == q2:   # valor muy repetido: dos grupos <= q / > q
            gs = [(f"<={q1:.4g}", lambda x, q=q1: x <= q), (f">{q1:.4g}", lambda x, q=q1: x > q)]
        else:
            gs = [(f"<{q1:.4g}", lambda x, q=q1: x < q), (f"{q1:.4g}-{q2:.4g}", lambda x, a=q1, b=q2: a <= x < b), (f">={q2:.4g}", lambda x, q=q2: x >= q)]
        cel = []
        for lab, fn in gs:
            a = [e for e in M1 if e["f"].get(k) is not None and fn(e["f"][k])]
            b = [e for e in M2 if e["f"].get(k) is not None and fn(e["f"][k])]
            cel.append(f"{lab}: m1 {fmt(a)} m2 {fmt(b)}")
            CANDS.append((min(wpct(a) - wpct(M1), wpct(b) - wpct(M2)) if len(a) >= 15 and len(b) >= 15 else -99,
                          len(a) >= 30 and len(b) >= 30,
                          nombre, k, lab, fn, len(a), len(b)))
        P(f"    {k:14s} | " + " | ".join(cel))
    return corte

# ---------------- A) reparto_compra (foto RugCheck en la 1.ª compra A / 1.er avistamiento X)
R = {}
for f in sorted(glob.glob("datos/escucha/reparto_compra_*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r.get("error") or not r.get("holders"): continue
        t = num(r["t_foto"])
        if t is None: continue
        if r["clave"] not in R or t < num(R[r["clave"]]["t_foto"]): R[r["clave"]] = r
filas = []; vacias = 0
for k, r in R.items():
    h = num(r["holders"]); top10 = num(r["top10_pct"])
    if (h or 0) <= 1 and not top10: vacias += 1; continue   # informe RugCheck vacío
    tc = num(r["t_compra"]); org = "X" if any(abs(x - tc) < 2 for x in Xt.get(k, [])) else "A"
    edad = None
    try:
        import datetime as dt
        edad = (num(r["t_foto"]) - dt.datetime.fromisoformat(r["creado"][:19]).replace(tzinfo=dt.timezone.utc).timestamp()) / 60
    except Exception: pass
    fe = dict(holders=h, top10=top10, top1=num(r["top1_pct"]), insiders_top=num(r["n_insiders_top"]), insiders_grafo=num(r["insiders_grafo"]),
              creador_saldo=(1.0 if (num(r["saldo_creador"]) or 0) > 0 else 0.0), liq_usd=num(r["liq_usd"]), score=num(r["score"]),
              edad_min=edad)
    filas.append((k, num(r["t_foto"]), fe, dict(org=org, liq=num(r["liq_usd"]))))
P("REPARTO Y HOLDERS AL VERLOS vs x2 (antes de -50 %, 24 h) | 3-dic | paper, solo estudio")
P("")
P(f"A) reparto_compra_*.tsv: {len(R)} tokens con foto RugCheck sin error ({vacias} con informe vacío fuera). Momento = t_foto.")
EA = construir("reparto", filas)
FA = ["holders", "top10", "top1", "insiders_top", "insiders_grafo", "creador_saldo", "liq_usd", "score", "edad_min"]
terciles("reparto todos", EA, FA)
terciles("reparto origen A", [e for e in EA if e["org"] == "A"], FA)
terciles("reparto origen X", [e for e in EA if e["org"] == "X"], FA)

# pista vieja: holders < 50 en la compra A
P("")
P("  Re-chequeo pista vieja 'holders <50 en la compra A -> 41 % x2 (n 29)':")
A_ = [e for e in EA if e["org"] == "A"]
if A_:
    corte = sorted(e["ts"] for e in A_)[len(A_) // 2]
    for lab, fn in (("holders <50", lambda e: e["f"]["holders"] < 50), ("holders >=50", lambda e: e["f"]["holders"] >= 50)):
        L = [e for e in A_ if fn(e)]
        P(f"    origen A {lab:13s} total {fmt(L)} | m1 {fmt([e for e in L if e['ts'] < corte])} | m2 {fmt([e for e in L if e['ts'] >= corte])}")
    L = [e for e in EA if e["f"]["holders"] < 50]
    P(f"    todos    holders <50   total {fmt(L)}")

# ---------------- B) meta_tokens (consulta RugCheck cuando se bajan velas, más tarde)
P("")
filas = []
for k, r in META.items():
    T = num(r["consulta_ts"]); h = num(r["holders"])
    if T is None or h is None: continue
    edad = None
    try:
        import datetime as dt
        edad = (T - dt.datetime.fromisoformat(r["detectado"][:19]).replace(tzinfo=dt.timezone.utc).timestamp()) / 60
    except Exception: pass
    fe = dict(holders=h, top10=num(r["top10_pct"]), insiders_grafo=num(r["insiders_grafo"]), n_tok_creador=num(r["n_tokens_creador"]),
              redes_insiders=float(len([x for x in (r["redes_insiders"] or "").split(";") if x])), score=num(r["score"]), edad_min=edad)
    filas.append((k, T, fe, {}))
P(f"B) meta_tokens.tsv: {len(META)} tokens. Momento = consulta_ts (suele ser horas después de la compra A).")
EB = construir("meta", filas)
terciles("meta todos", EB, ["holders", "top10", "insiders_grafo", "n_tok_creador", "redes_insiders", "score", "edad_min"])

# ---------------- C) universo_escaneos (primera fila con holders de cada token)
P("")
U = {}
for r in csv.DictReader(open("datos/universo_escaneos.tsv"), delimiter="\t"):
    if not r["ts"] or not r["holders"]: continue
    if r["token"] not in U or int(r["ts"]) < int(U[r["token"]]["ts"]): U[r["token"]] = r
filas = []
for k, r in U.items():
    org, tr = num(r["organicos1h"]), num(r["traders1h"])
    fe = dict(holders=num(r["holders"]), top_holders=num(r["top_holders"]), hold_chg1h=num(r["hold_chg1h"]), hold_chg5m=num(r["hold_chg5m"]),
              netos1h=num(r["netos1h"]), organic_score=num(r["organic_score"]), org_trad=(org / tr if org is not None and tr else None))
    filas.append((k, int(r["ts"]), fe, dict(liq=num(r["liq"]), mc=num(r["mc"]), c1=num(r["c1"]))))
P(f"C) universo_escaneos.tsv: {len(U)} tokens con holders (1.ª fila con holders). Momento = ts del escaneo.")
EC = construir("universo", filas)
terciles("universo todos", EC, ["holders", "top_holders", "hold_chg1h", "hold_chg5m", "netos1h", "organic_score", "org_trad"])

# ---------------- captura de las 1-2 mejores condiciones
def trail(e):
    mx = e["p_in"]
    for c in e["v"]:
        if c[0] < e["t_in"]: continue
        o, h, l, cl = c[1:5]; nv = mx * 0.7
        if l <= nv: return min(o, cl, nv) / e["p_in"]
        mx = max(mx, h)
    return e["v"][-1][4] / e["p_in"]
def tpsl(e):
    vv = [c for c in e["v"] if c[0] >= e["t_in"]]
    for i, c in enumerate(vv):
        x = c[4] / e["p_in"]
        if x >= 2 or x <= 0.5: return (vv[i + 1][1] if i + 1 < len(vv) else c[4]) / e["p_in"]
    return vv[-1][4] / e["p_in"] if vv else 1.0
usd = lambda m: 20 * m * 0.94 - 20
def cap(lab, L, corte):
    L = [e for e in L if e["fu"] == "1m"]
    for nm, fn in (("trail30 real", trail), ("TP x2/SL -50", tpsl)):
        u = sorted(((usd(fn(e)), e) for e in L), key=lambda z: -z[0])
        P(f"    {lab:44s} {nm:13s} n {len(u):3d} | total {sum(x for x, _ in u):+7.1f} | sin top3 {sum(x for x, _ in u[3:]):+7.1f} | "
          f"m1 {sum(x for x, e in u if e['ts'] < corte):+7.1f} | m2 {sum(x for x, e in u if e['ts'] >= corte):+7.1f}")
P("")
P("D) CAPTURA (solo velas 1 min; entrada cierre del minuto siguiente; 20 USD, 6 % costos). Mejores 2 celdas por min(dif W vs base en m1, en m2) con n>=30 en CADA mitad:")
CANDS.sort(key=lambda x: -x[0])
FUER = [c for c in CANDS if c[1]]
DS = {"reparto todos": EA, "reparto origen A": [e for e in EA if e["org"] == "A"], "reparto origen X": [e for e in EA if e["org"] == "X"],
      "meta todos": EB, "universo todos": EC}
for nombre, E in (("reparto todos", EA), ("meta todos", EB), ("universo todos", EC)):
    corte = sorted(e["ts"] for e in E)[len(E) // 2]
    cap(f"BASE sin filtro [{nombre}]", E, corte)
for s, ok, nombre, k, lab, fn, n1, n2 in FUER[:2]:
    E = DS[nombre]; corte = sorted(e["ts"] for e in E)[len(E) // 2]
    P(f"   celda: [{nombre}] {k} {lab} (m1 n {n1}, m2 n {n2}, peor dif vs base {s:+.0f} pp)")
    cap(f"[{nombre}] {k} {lab}", [e for e in E if e["f"].get(k) is not None and fn(e["f"][k])], corte)
P("")
P("   Ranking de celdas (peor dif W vs base entre mitades, n>=15 por mitad), top 10:")
for s, ok, nombre, k, lab, fn, n1, n2 in CANDS[:10]:
    P(f"    {s:+4.0f} pp  [{nombre}] {k} {lab} (n {n1}/{n2}){'' if ok else ' pista débil (n<30 en alguna mitad)'}")
A_ = [e for e in EA if e["org"] == "A"]; corte = sorted(e["ts"] for e in A_)[len(A_) // 2]
P("")
P("   Captura pista vieja:")
cap("[reparto origen A] holders <50", [e for e in A_ if e["f"]["holders"] < 50], corte)
cap("BASE sin filtro [reparto origen A]", A_, corte)
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/reparto_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
