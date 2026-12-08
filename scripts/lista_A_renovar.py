"""Renovar lista A (Fran OK 8-dic 16:14 UTC: "si a todo lo del mensaje"). Paper, solo lectura, gratis.

Fuente: trades del grabador Solana (rama datos-solana-min, pump.fun curva + PumpSwap, con billetera, SOL y precio), 4-dic -> hoy.
Por billetera x token: SOL comprado/vendido, tokens comprados/vendidos (sol/precio). Ganancia realizada = SOL vendido - costo
proporcional de lo vendido (costo medio). Se separa EN MUESTRA (antes de CORTE) y FUERA DE MUESTRA (desde CORTE) para ver si
las billeteras que ganaron antes siguen ganando después (si no, elegir por PnL pasado no sirve).

Limpieza (criterios, no dato): bots = >200 trades/día o mediana de trade <0,02 SOL; sándwich = compra y venta del mismo token
en el mismo segundo en >=20 % de sus tokens; grupos = billeteras que compran el mismo token en el mismo segundo en >=3 tokens
(se cuentan como un operador, se queda la de mayor PnL).
Candidata A (criterios): en muestra >=8 tokens cerrados, PnL >=5 SOL, gana en >=40 % de los cerrados y PnL sin su mejor token >0.
Salida: datos/estudios/listaA/candidatas.tsv y datos/estudios/integral/lista_A_renovar.txt."""
import collections, datetime as dt, gzip, io, json, os, statistics as st, subprocess, sys

CORTE = int(os.environ.get("CORTE", dt.datetime(2026, 12, 7, 12, tzinfo=dt.timezone.utc).timestamp()))
RAMA = "origin/datos-solana-min"
OUT_T, OUT_X = "datos/estudios/listaA/candidatas.tsv", "datos/estudios/integral/lista_A_renovar.txt"

subprocess.run(["git", "fetch", "-q", "origin", "+datos-solana-min:refs/remotes/origin/datos-solana-min"], check=True)
fs = sorted(l for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", RAMA], capture_output=True, text=True).stdout.split()
            if l.startswith("solana_min/2026") and l.endswith(".jsonl.gz"))

# pos[(w, m)] = [sol_in, sol_out, tok_in, tok_out, n, t0, t1, mismo_seg]   por periodo (0 muestra, 1 fuera)
pos = [collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0, 0, 0, 0]) for _ in range(2)]
ntr = collections.Counter(); tam = collections.defaultdict(list); dias = collections.defaultdict(set)
cob = collections.defaultdict(set)  # (mint, ts) -> compradores en ese segundo (para grupos)
ult = {}  # (w, m) -> (ts, tipo) del trade anterior (sándwich)
vistos = set(); filas = 0; grandes = 0
for f in fs:
    raw = subprocess.run(["git", "show", f"{RAMA}:{f}"], capture_output=True).stdout
    try:
        lines = gzip.GzipFile(fileobj=io.BytesIO(raw)).read().decode().splitlines()
    except Exception:
        continue
    for l in lines:
        try: d = json.loads(l)
        except ValueError: continue
        tt = d.get("txType") or ""; w = d.get("trader"); m = d.get("mint"); s = d.get("sol"); p = d.get("precio")
        if tt not in ("buy", "sell", "ps_buy", "ps_sell") or not w or not m or not s or not p or p <= 0: continue
        if s > 200: grandes += 1; continue  # criterio: >200 SOL en un trade de memecoin = casi siempre pool con otra moneda de cotización
        sig = hash(d.get("sig") or l)
        if sig in vistos: continue  # turnos que se solapan
        vistos.add(sig); filas += 1
        ts = int(d.get("ts") or d.get("t") or 0); per = 0 if ts < CORTE else 1
        buy = tt.endswith("buy"); tok = s / p
        r = pos[per][(w, m)]
        if buy: r[0] += s; r[2] += tok
        else: r[1] += s; r[3] += tok
        r[4] += 1; r[5] = r[5] or ts; r[6] = ts
        pv = ult.get((w, m))
        if pv and pv[0] == ts and pv[1] != buy: r[7] = 1
        ult[(w, m)] = (ts, buy)
        ntr[w] += 1; dias[w].add(ts // 86400)
        if len(tam[w]) < 400: tam[w].append(s)
        if buy and per == 0: cob[(m, ts)].add(w)
    del lines, raw
vistos.clear(); ult.clear()


def resumen(P):
    """Por billetera: tokens, cerrados, pnl realizado, ganadores, mejor token, sándwich."""
    R = collections.defaultdict(lambda: dict(tok=0, cer=0, pnl=0.0, gan=0, mejor=0.0, sand=0, inv=0.0, pnls=[]))
    for (w, m), (si, so, ti, to, n, t0, t1, ms) in P.items():
        x = R[w]; x["tok"] += 1; x["sand"] += ms; x["inv"] += si
        if ti <= 0 or so <= 0: continue
        if to > 1.1 * ti or si < 0.01 or si > 100: x["inc"] = x.get("inc", 0) + 1; continue  # vendió más de lo que compró en la ventana (compra antes del grabador, creador o transferencia): incompleta, fuera
        frac = min(1.0, to / ti); pnl = so - si * frac
        x["pnl"] += pnl; x["pnls"].append(pnl); x["mejor"] = max(x["mejor"], pnl)
        if frac >= 0.9:
            x["cer"] += 1; x["gan"] += pnl > 0
    return R


R0, R1 = resumen(pos[0]), resumen(pos[1])
bot = {w for w in ntr if ntr[w] / max(1, len(dias[w])) > 200 or (tam[w] and st.median(tam[w]) < 0.02)}
sand = {w for w, x in R0.items() if x["tok"] >= 5 and x["sand"] / x["tok"] >= 0.2}
# grupos: pares que compran el mismo token en el mismo segundo en >=3 tokens distintos
par = collections.Counter()
for (m, ts), ws in cob.items():
    if 2 <= len(ws) <= 12:
        L = sorted(ws)
        for i in range(len(L)):
            for j in range(i + 1, len(L)): par[(L[i], L[j], m)] = 1
pt = collections.Counter((a, b) for a, b, m in par)
grupo = {}
def raiz(x):
    while grupo.get(x, x) != x: x = grupo[x]
    return x
for (a, b), n in pt.items():
    if n >= 3:
        ra, rb = raiz(a), raiz(b)
        if ra != rb: grupo[rb] = ra

cand = []
for w, x in R0.items():
    if w in bot or w in sand: continue
    if x["cer"] >= 8 and x["pnl"] >= 5 and x["gan"] / x["cer"] >= 0.4 and x["pnl"] - x["mejor"] > 0:
        cand.append(w)
# un operador por grupo: el de mayor PnL
mejor_g = {}
for w in cand:
    g = raiz(w)
    if g not in mejor_g or R0[w]["pnl"] > R0[mejor_g[g]]["pnl"]: mejor_g[g] = w
cand_op = sorted(set(mejor_g.values()), key=lambda w: -R0[w]["pnl"])

A_hoy = set()
try:
    A_hoy = {l.split("\t")[0] for l in open("datos/watchlist_A_oper.tsv") if not l.startswith("direccion")}
except OSError:
    pass

out = []; pr = lambda *a: out.append(" ".join(str(z) for z in a))
f0 = dt.datetime.fromtimestamp(min(r[5] for r in pos[0].values() if r[5]), dt.timezone.utc).strftime("%d-%m %H:%M")
f1 = dt.datetime.fromtimestamp(max(r[6] for r in pos[1].values() if r[6]), dt.timezone.utc).strftime("%d-%m %H:%M") if pos[1] else "-"
fc = dt.datetime.fromtimestamp(CORTE, dt.timezone.utc).strftime("%d-%m %H:%M")
pr(f"RENOVAR LISTA A con trades del grabador Solana (pump.fun curva + PumpSwap). {filas:,} trades, {len(ntr):,} billeteras.")
pr(f"En muestra {f0} -> {fc} UTC | fuera de muestra {fc} -> {f1} UTC. Ganancia realizada en SOL (costo medio), sin costos.")
pr(f"Trades >200 SOL fuera: {grandes:,} | posiciones fuera (vendió más de lo comprado en la ventana, o >100 SOL en un token: otra cotización o creador de mercado): {sum(x.get('inc', 0) for x in R0.values()):,}")
pr(f"Limpieza: bots {len(bot):,} | sándwich {len(sand):,} | billeteras en grupos {len(grupo):,} (criterios en el encabezado del script)")
pr(f"Candidatas (criterio: >=8 cerrados, PnL >=5 SOL, gana >=40 %, sin su mejor token >0): {len(cand)} billeteras = {len(cand_op)} operadores")
pr(f"De la lista A actual (227 operadores, 16-nov) aparecen en el grabador: {len(A_hoy & set(ntr))} | cumplen el criterio hoy: {len(A_hoy & set(cand))}")
pr("")
pr("FUERA DE MUESTRA (¿siguen ganando?): suma de PnL realizado de cada grupo en el periodo nuevo")
def bloque(nom, W):
    W = [w for w in W if w in R1 and R1[w]["tok"] > 0]
    if not W: pr(f"  {nom}: 0 activas"); return
    p = [R1[w]["pnl"] for w in W]; g = sum(v > 0 for v in p)
    s3 = sorted(p, reverse=True)
    pr(f"  {nom}: activas {len(W)} | ganan {g} ({g/len(W):.0%}) | PnL {sum(p):+.1f} SOL | sin top3 {sum(s3[3:]):+.1f} | mediana {st.median(p):+.2f}")
bloque("Candidatas nuevas", cand_op)
otras = [w for w, x in R0.items() if w not in bot and w not in sand and x["cer"] >= 8]
bloque("BASE: todas las no-bot con >=8 cerrados", otras)
bloque("Lista A actual (16-nov)", A_hoy)
pr("")
pr("TOP 40 candidatas (en muestra -> fuera de muestra)")
pr("billetera | cerrados | gana % | PnL SOL | sin mejor | fuera: tokens, PnL | en A actual")
os.makedirs(os.path.dirname(OUT_T), exist_ok=True)
with open(OUT_T, "w") as fo:
    fo.write("direccion\toperador\tcerrados\tgana_pct\tpnl_sol\tpnl_sin_mejor\tfuera_tokens\tfuera_pnl_sol\ten_A_actual\n")
    for i, w in enumerate(cand_op):
        x = R0[w]; y = R1.get(w, dict(tok=0, pnl=0.0))
        fila = [w, raiz(w)[:6], x["cer"], round(100 * x["gan"] / x["cer"]), round(x["pnl"], 2), round(x["pnl"] - x["mejor"], 2),
                y["tok"], round(y["pnl"], 2), "si" if w in A_hoy else "no"]
        fo.write("\t".join(map(str, fila)) + "\n")
        if i < 40: pr(" | ".join(map(str, fila[:1] + fila[2:])))
os.makedirs(os.path.dirname(OUT_X), exist_ok=True)
open(OUT_X, "w").write("\n".join(out) + "\n")
print("\n".join(out))
if os.environ.get("DIAG"):
    otr = sorted(((R1[w]["pnl"], w) for w in otras if w in R1), reverse=True)[:5]
    for v, w in otr:
        mm = sorted(((so - si * min(1, to / ti), m, si, so) for (ww, m), (si, so, ti, to, *_ ) in pos[1].items() if ww == w and ti > 0 and to <= 1.1 * ti and si >= 0.01), reverse=True)[:2]
        print("DIAG", w[:8], round(v, 1), [(round(a, 1), m[:10], round(si, 2), round(so, 2)) for a, m, si, so in mm])
