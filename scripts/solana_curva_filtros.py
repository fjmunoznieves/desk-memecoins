"""Filtros para reglas 1 y 2 (Fran 6-dic 13:33 UTC: "el problema es que no tienes filtros para las reglas 1,2").
Rasgos de la CURVA (antes de migrar, grabador pump.fun, solo trades previos a la migración) de cada token M:
compradores distintos, top10 holders (% de 1e9), creador (% que aún tiene, vendió sí/no), bundle (% comprado en los 2 s tras nacer por otros),
minutos nacimiento→migración, SOL comprado, % de compras. Se cruzan con el resultado de R1/R2 en M (y BASE = todo cruce de 0,1/0,15M en M).
Descriptivo; con n chico. Salida integral/solana_curva_filtros.txt"""
import os, io, contextlib, glob, gzip, json, collections
os.environ["SALIDA"] = "/dev/null"
src = open("scripts/solana_rango_forward.py").read(); g = {}
with contextlib.redirect_stdout(io.StringIO()): exec(src[src.index("import os"):src.index("O2 = []")], g)
S, res, np = g["S"], g["res"], g["np"]
Mt = {x["s"]["tok"]: x["s"]["t0"] for x in S if x["s"]["u"] == "M"}
mig = json.load(open("datos/estudios/solana_migraciones/migraciones_grabador.json"))
ev = collections.defaultdict(list); cre = {}
for f in glob.glob(os.environ.get("RAMA", "/tmp/rama_solana") + "/solana_min/*/*.jsonl.gz"):
    try:
        for l in gzip.open(f, "rt"):
            if '"mint"' not in l: continue
            d = json.loads(l); m = d.get("mint")
            if m not in Mt: continue
            if d.get("txType") == "create": cre[m] = (d.get("traderPublicKey"), d.get("t") or d.get("ts"))
            elif d.get("txType") in ("buy", "sell"): ev[m].append(d)
    except Exception: pass
F = {}
for m, L in ev.items():
    tm = float(mig.get(m, 0)); L = sorted({d["sig"]: d for d in L if d.get("sig") and float(d.get("t") or 0) <= tm}.values(), key=lambda d: float(d["t"]))
    if len(L) < 20 or m not in cre: continue
    cr, tc = cre[m]; tc = float(tc or L[0]["t"])
    tok = collections.defaultdict(float); compras = 0; solc = 0; bund = 0
    for d in L:
        q = d["sol"] / d["precio"] if d.get("precio") else 0
        if d["txType"] == "buy":
            tok[d["trader"]] += q; compras += 1; solc += d["sol"]
            if d["trader"] != cr and float(d["t"]) - tc <= 2: bund += q
        else: tok[d["trader"]] -= q
    pos = sorted((v for k, v in tok.items() if v > 0), reverse=True)
    F[m] = dict(compradores=len({d["trader"] for d in L if d["txType"] == "buy"}), top10=sum(pos[:10]) / 1e9, creador_tiene=max(0, tok.get(cr, 0)) / 1e9,
                creador_vendio=float(any(d["txType"] == "sell" and d["trader"] == cr for d in L)), bundle=bund / 1e9,
                min_a_migrar=(tm - tc) / 60, sol_comprado=solc, pct_compras=compras / len(L), trades=len(L))
O = []
def p(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
p(f"FILTROS DE CURVA (grabador) PARA R1/R2 EN M | M con velas {len(Mt)} | con curva completa grabada {len(F)}")
for nom, L, v, en in (("R1 0,1M vel<=80 TP x2/-50", 0.1, 80, "TP x2 / piso -50 %"), ("R2 0,15M vel<=40 trail20 x1,5/-35", 0.15, 40, "trailing 20 % desde x1.5 / piso -35 %")):
    for etq, vv in (("regla", v), ("BASE todo cruce del nivel", 1e9)):
        C = [(F[x["s"]["tok"]], 20 * res(i, en)[0]) for i, x in enumerate(S) if x["s"]["u"] == "M" and x["L"] == L and x["vel"] <= vv and x["s"]["tok"] in F]
        if not C: continue
        p(f"\n=== {nom} | {etq}: n {len(C)} con curva | acierto {100*sum(r > 0 for _, r in C)/len(C):.0f} % | {sum(r for _, r in C):+.0f}")
        for k in ["compradores", "top10", "creador_tiene", "creador_vendio", "bundle", "min_a_migrar", "sol_comprado", "pct_compras", "trades"]:
            X = [f[k] for f, _ in C]
            if k == "creador_vendio": cortes = [0.5]; nm = ["no vendió", "vendió"]
            else: cortes = list(np.quantile(X, [1/3, 2/3])); nm = ["bajo", "medio", "alto"]
            bordes = [-1e18] + cortes + [1e18]; t = []
            for j in range(len(nm)):
                G = [r for f, r in C if bordes[j] < f[k] <= bordes[j + 1]]
                t.append(f"{nm[j]} n{len(G)} {100*sum(r > 0 for r in G)/max(1, len(G)):.0f} % {sum(G):+.0f}")
            p(f"   {k} (cortes {', '.join(f'{c:.3g}' for c in cortes)}): " + " | ".join(t))
open("datos/estudios/integral/solana_curva_filtros.txt", "w").write("\n".join(O) + "\n")
