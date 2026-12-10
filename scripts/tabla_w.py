"""Tabla del frente W en el formato que pide Fran (9-dic): cadena | medidas | acierto | ganancias / pérdidas | neto | sin top3 | mitades.
USD por entrada de 20, costos 6 %, anotadas a 24 h (datos/frente_w.tsv). Incluye W-3 (BSC, mitad x2 + trail 30 %, campo usd20_b)."""
import csv
R = [r for r in csv.DictReader(open("datos/frente_w.tsv"), delimiter="\t") if r["estado"] == "medido"]
f = lambda x: f"{x:+.1f}".replace(".", ",").replace("-", "−")
def fila(nom, L, k="usd20"):
    if not L: return
    u = [float(r[k]) for r in L]; s = sorted(u, reverse=True); Lo = sorted(L, key=lambda r: int(r["ts"])); h = len(L) // 2
    ac = sum(r["motivo"] == "TP x2" for r in L)
    print(f"| {nom} | {len(L)} | {ac/len(L)*100:.0f} % ({ac} TP) | {f(sum(x for x in u if x > 0))} / {f(sum(x for x in u if x < 0))} | {f(sum(u))} | {f(sum(s[3:]))} | "
          f"{f(sum(float(r[k]) for r in Lo[:h]))} / {f(sum(float(r[k]) for r in Lo[h:]))} |")
c = lambda x: [r for r in R if r["cadena"] in x]
mix = lambda L: [dict(r, x=r["usd20_b"] if r["cadena"] == "bsc" and r.get("usd20_b") else r["usd20"]) for r in L]
print("| cadena | medidas | acierto | ganancias / pérdidas | neto | sin top3 | mitades |\n|---|---|---|---|---|---|---|")
fila("BSC", c(["bsc"])); fila("Robinhood", c(["robinhood"])); fila("BSC + RH", c(["bsc", "robinhood"])); fila("Solana", c(["solana"])); fila("Total W", R)
fila("BSC W-3", [r for r in c(["bsc"]) if r.get("usd20_b")], "usd20_b"); fila("BSC W-3 + RH W", mix(c(["bsc", "robinhood"])), "x"); fila("Total (W-3 en BSC)", mix(R), "x")
# 9-dic 13:57 UTC (Fran): W-R reevaluador cada 5 min (BSC salida W-3, RH salida W-4), datos/frente_wr.tsv
import os
if os.path.exists("datos/frente_wr.tsv"):
    WR = [dict(r, motivo=("TP x2" if r["motivo"].startswith(("TP", "mitad")) else r["motivo"])) for r in csv.DictReader(open("datos/frente_wr.tsv"), delimiter="\t") if r["estado"] == "medido"]
    fila("W-R BSC (reevaluación)", [r for r in WR if r["cadena"] == "bsc"]); fila("W-R Robinhood (reevaluación)", [r for r in WR if r["cadena"] == "robinhood"])
# 10-dic 00:35 UTC (guía "strategy researcher": no excluir pools vaciados = sesgo de supervivencia). Las señales "sin datos" (sin velas GT,
# casi todas desaparecidas de DexScreener = probables rugs) NO entran a la tabla; se muestra el peor caso (pérdida total de 20 USD c/u).
SD = [r for r in csv.DictReader(open("datos/frente_w.tsv"), delimiter="\t") if r["estado"].startswith("sin datos")]
if SD:
    cc = {k: sum(1 for r in SD if r["cadena"] == k) for k in ("bsc", "robinhood", "solana")}
    print(f"\nSin datos (fuera de la tabla, probables rugs): {len(SD)} señales (BSC {cc['bsc']}, RH {cc['robinhood']}, Solana {cc['solana']}); "
          f"peor caso −{20 * len(SD)} USD (Total W {sum(float(r['usd20']) for r in R) - 20 * len(SD):+.1f})".replace(".", ","))
