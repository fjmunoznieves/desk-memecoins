"""Integral jueves (3-dic): variables sobre consensos en vivo (solo lectura).
(2) qué A estaban dentro, (3) token al entrar (meta_tokens), (6) hora y día.
Resultado por consenso = trail30 de salidas_sombra (SEG), 20 USD, 6 % costos -> USD = 20*pct/100 - 1,2. Ganador = USD > 0."""
import csv, glob, json, sys, collections, datetime as dt, statistics as st
C = json.load(open(sys.argv[1]))
seen = set(); R = []
for tok, ts, sym, t30, mx, pool, pr in C:
    if tok in seen or t30 in ("", None): continue
    seen.add(tok); u = 20 * float(t30) / 100 - 1.2
    R.append(dict(tok=tok, ts=ts, sym=sym, pool=pool, pct=float(t30), usd=u, g=u > 0))
R.sort(key=lambda x: x["ts"]); corte = R[len(R)//2]["ts"]
out = []; p = lambda *a: out.append(" ".join(str(x) for x in a))
def res(s):
    if not s: return "-"
    u = sorted(x["usd"] for x in s); sin3 = sum(u[:-3]) if len(u) > 3 else float("nan")
    return f"n {len(s):3d} gana {sum(x['g'] for x in s):2d} ({sum(x['g'] for x in s)/len(s):4.0%}) USD {sum(u):+7.1f} sin top3 {sin3:+7.1f} | m1 {sum(x['usd'] for x in s if x['ts']<corte):+6.1f} m2 {sum(x['usd'] for x in s if x['ts']>=corte):+6.1f}"
p(f"Consensos en vivo medidos (trail30): {len(R)}; base: {res(R)}")
# (2) A dentro
ops = collections.defaultdict(set)
pools = {x["pool"]: x for x in R}
for f in sorted(glob.glob("datos/escucha/ev_2026*.tsv")):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] not in ("A_compra", "C_consenso"): continue
        x = pools.get(r["clave"])
        if not x: continue
        try: t = float(r["block_ts"] or r["recv_ts"])
        except ValueError: continue
        if x["ts"] - 3600 <= t <= x["ts"] + 60:
            ops[x["tok"]].add(r["billetera"][:6])
for x in R: x["ops"] = ops.get(x["tok"], set())
p(f"\n(2) Qué A estaban dentro (compras A de la escucha 1 h antes hasta 60 s después de la entrada). Con dato: {sum(1 for x in R if x['ops'])}/{len(R)}")
cnt = collections.Counter(o for x in R for o in x["ops"])
p("  billetera | consensos | resultado de esos consensos")
for o, n in cnt.most_common():
    if n < 4: break
    s = [x for x in R if o in x["ops"]]
    p(f"  {o} | {res(s)}")
for k in (2, 3, 4):
    p(f"  con >= {k} A distintas: {res([x for x in R if len(x['ops']) >= k])}  | menos: {res([x for x in R if 0 < len(x['ops']) < k])}")
# (3) meta_tokens
M = {r["clave"]: r for r in csv.DictReader(open("datos/escucha/meta_tokens.tsv"), delimiter="\t")}
p(f"\n(3) Token al entrar (meta_tokens RugCheck/creador). Con dato: {sum(1 for x in R if x['tok'] in M)}/{len(R)}")
def num(v):
    try: return float(v)
    except Exception: return None
for campo in ("top10_pct", "holders", "n_tokens_creador", "insiders_grafo", "score"):
    vals = [(num(M[x["tok"]].get(campo)), x) for x in R if x["tok"] in M and num(M[x["tok"]].get(campo)) is not None]
    if len(vals) < 15: p(f"  {campo}: pocos datos ({len(vals)})"); continue
    vs = sorted(v for v, _ in vals); med = vs[len(vs)//2]
    p(f"  {campo} (mediana {med:g}): bajo {res([x for v,x in vals if v < med])}")
    p(f"  {'':{len(campo)}}               alto {res([x for v,x in vals if v >= med])}")
# (6) hora y día
p("\n(6) Hora UTC de la entrada")
for a, b in ((0, 6), (6, 12), (12, 18), (18, 24)):
    p(f"  {a:02d}-{b:02d} UTC: {res([x for x in R if a <= dt.datetime.fromtimestamp(x['ts'], dt.UTC).hour < b])}")
p("  Día:")
for d in sorted({dt.datetime.fromtimestamp(x['ts'], dt.UTC).date() for x in R}):
    p(f"  {d}: {res([x for x in R if dt.datetime.fromtimestamp(x['ts'], dt.UTC).date() == d])}")
p("\nAviso: n chico, sin tope de capital (eso va en la simulación base); varios cortes probados -> riesgo de azar.")
txt = "\n".join(out); print(txt); open("datos/estudios/integral/variables_3dic.txt", "w").write(txt + "\n")
