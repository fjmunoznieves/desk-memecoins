"""Cruce integral (Fran 6-dic 10:03 UTC): 3 reglas congeladas × billeteras B (148, compradores previos a resurrecciones, 180 días; datos/vector_ops_B_148.tsv,
primera compra por token). Cuenta B distintas que compraron ANTES del cruce. Universos C (180 d, sesgado), V y M. Descriptivo."""
import os, io, contextlib, csv, collections
os.environ["SALIDA"] = "/dev/null"
B = collections.defaultdict(list)
for r in csv.DictReader(open("datos/vector_ops_B_148.tsv"), delimiter="\t"):
    try: B[r["token"]].append((float(r["primera_compra"]), r["billetera"]))
    except Exception: pass
src = open("scripts/solana_rango.py").read()
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
p(f"BILLETERAS B × 3 REGLAS (tokens con alguna compra B: {len(B)})")
REG = [("R1 0,1M", 0.1, 80, None, "TP x2 / piso -50 %"), ("R2 0,15M", 0.15, 40, None, "trailing 20 % desde x1.5 / piso -35 %"), ("R3 0,5M", 0.5, 20, .3, "TP x3 / piso -50 %")]
for U in ("C", "VM"):
    os.environ["UNIV"] = U; g = {}
    with contextlib.redirect_stdout(io.StringIO()): exec(src[src.index("import os"):src.index("CAND = []")], g)
    for nom, L, v, rt, en in REG:
        G = collections.defaultdict(list)
        for i, x in enumerate(g["S"]):
            if x["L"] != L or x["vel"] > v or (rt is not None and x["retro"] > rt): continue
            tc = x["s"]["ts"][x["k"]]; nb = len({b for ts, b in B.get(x["s"]["tok"], []) if ts <= tc})
            G[(x["s"]["u"], "con B antes" if nb else "sin B antes")].append(20 * g["res"](i, en)[0])
        p(f"   {nom}: " + " | ".join(f"{u} {k} n{len(r)} {100*sum(z > 0 for z in r)/len(r):.0f} % {sum(r):+.0f}" for (u, k), r in sorted(G.items())))
open("datos/estudios/integral/solana_rango_B.txt", "w").write("\n".join(O) + "\n")
