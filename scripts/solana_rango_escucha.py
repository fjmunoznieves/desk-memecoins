"""Cruce integral (Fran 6-dic 10:03 UTC): 3 reglas congeladas × billeteras A al segundo (escucha desde 21-nov: A_compra por mint o pool).
Universos V y M (los que caen en el periodo de la escucha). Cuenta billeteras A distintas que compraron ANTES del cruce (6 h y desde el nacimiento). Descriptivo."""
import os, io, contextlib, glob, gzip, json, csv, collections
os.environ["SALIDA"] = "/dev/null"; os.environ["UNIV"] = "VM"
src = open("scripts/solana_rango.py").read(); g = {}
with contextlib.redirect_stdout(io.StringIO()): exec(src[src.index("import os"):src.index("CAND = []")], g)
S, res = g["S"], g["res"]
pools = collections.defaultdict(set)
for f in glob.glob("datos/estudios/solana_hist/vida/velas_*.jsonl.gz"):
    for l in gzip.open(f, "rt"):
        d = json.loads(l)
        for p in d.get("pools") or []: pools[d["tok"]].add(p.get("pool"))
for l in gzip.open("datos/estudios/solana_migraciones/velas.jsonl.gz", "rt"):
    d = json.loads(l); pools[d["tok"]].add(d.get("pool"))
clave_tok = {}
for t, ps in pools.items():
    clave_tok[t] = t
    for p in ps:
        if p: clave_tok[p] = t
A = collections.defaultdict(list); t_min = 1e18; t_max = 0
for f in glob.glob("datos/escucha/ev_*.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r["tipo"] != "A_compra": continue
        t = clave_tok.get(r["clave"])
        ts = float(r["block_ts"] or r["recv_ts"]); t_min = min(t_min, ts); t_max = max(t_max, ts)
        if t: A[t].append((ts, r["billetera"]))
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
import time
p(f"ESCUCHA A × 3 REGLAS (escucha {time.strftime('%d-%m %H:%M', time.gmtime(t_min))} → {time.strftime('%d-%m %H:%M', time.gmtime(t_max))} UTC; solo cruces dentro de ese periodo; tokens con A_compra mapeados: {len(A)})")
REG = [("R1 0,1M", 0.1, 80, None, "TP x2 / piso -50 %"), ("R2 0,15M", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"), ("R3 0,5M", 0.5, 20, .3, "TP x3 / piso -50 %")]
for nom, L, v, rt, en in REG:
    G = collections.defaultdict(list)
    for i, x in enumerate(S):
        if x["L"] != L or x["vel"] > v or (rt is not None and x["retro"] > rt): continue
        tc = x["s"]["ts"][x["k"]]
        if not (t_min <= tc <= t_max): continue
        a6 = len({b for ts, b in A.get(x["s"]["tok"], []) if tc - 21600 <= ts <= tc}); ant = len({b for ts, b in A.get(x["s"]["tok"], []) if ts <= tc})
        grp = "sin A antes" if ant == 0 else ("1 A antes" if ant == 1 else "2+ A antes")
        G[(x["s"]["u"], grp)].append(20 * res(i, en)[0])
    p(f"   {nom}: " + " | ".join(f"{u} {grp} n{len(r)} {100*sum(z > 0 for z in r)/len(r):.0f} % {sum(r):+.0f}" for (u, grp), r in sorted(G.items())))
open("datos/estudios/integral/solana_rango_escucha.txt", "w").write("\n".join(O) + "\n")
