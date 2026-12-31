"""Regla LIQ>MC 100-200k CONGELADA (Fran OK 7-dic 15:19 UTC). Paper, solo registra y mide; NO cambiar.
Token Solana del escaneo (escaneos + ligero), PRIMERA foto con MC 100-200k y liq >= 15k; entra si en ESA foto liq > MC.
Medición igual al vigilante (velas GT 1 min 24 h, entrada apertura vela siguiente, cierre sostenido 2 velas, TP x2 / piso -50 %, 6 % costos, 20 USD).
'abierta' = aún no cumple 24 h: se valora al último cierre sostenido (provisional).
Estudio: 18-nov->4-dic velas 1 h n22 +198 (1 min n20 +58). Archivos: datos/liq_mc_100_200.tsv, _resumen.txt. Uso: [registrar|medir|resumen|todo] [max]"""
import csv, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vigilante_50_100k as V
V.F = "datos/liq_mc_100_200.tsv"
CONGELADO = 1796656740  # 2026-12-07 15:19 UTC
FIN_ESTUDIO = 1796428800  # 2026-12-05 00:00 UTC (el estudio usó hasta el 4-dic)
def registrar():
    R = V.leer(); ya = {r["token"] for r in R}; vistos = set(); filas = []
    for fx in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        if not os.path.exists(fx): continue
        for r in csv.DictReader(open(fx), delimiter="\t"):
            if r.get("cadena") != "solana": continue
            try: filas.append((float(r["ts"]), float(r["mc"]), float(r["liq"] or 0), r))
            except Exception: pass
    filas.sort(key=lambda z: z[0]); n = 0
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in vistos or not (100000 <= mc < 200000) or lq < 15000: continue
        vistos.add(t)
        if t in ya or lq <= mc: continue
        ya.add(t); n += 1
        d = {k: r.get(k, "") for k in V.COLS if k in r}
        d.update(ts=int(ts), token=t, pump=int(t.lower().endswith(("pump", "bonk", "moon"))), liq_mc=f"{lq/mc:.3f}", estado="pendiente")
        R.append(d)
    V.guardar(R); print("liq>MC 100-200k: registrados nuevos", n, "| total", len(R))
def bloque(et, S):
    if not S: return [f"  {et}: n 0"]
    u = [20 * float(r["res_tp2_m50"]) for r in S]; n = len(u); S2 = sorted(S, key=lambda r: float(r["ts"])); h = n // 2
    gp = sum(v for v in u if v > 0); pp = sum(v for v in u if v <= 0)
    return [f"  {et}: n {n} | ganan {sum(v>0 for v in u)} ({100*sum(v>0 for v in u)/n:.0f} %, equilibrio ~39 %) | ganancias {gp:+.1f} | pérdidas {pp:+.1f} | NETO {gp+pp:+.1f} | "
            f"sin top3 {sum(sorted(u)[:-3]) if n > 3 else 0:+.1f} | mitades {sum(20*float(r['res_tp2_m50']) for r in S2[:h]):+.1f} / {sum(20*float(r['res_tp2_m50']) for r in S2[h:]):+.1f}"]
def resumen():
    T = V.leer(); R = [r for r in T if r["estado"] == "medido"]
    out = [f"LIQ>MC 100-200k congelada (paper, TP x2/-50, 20 USD, 6 % costos) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | medidos {len(R)} | pendientes {sum(r['estado']=='pendiente' for r in T)} | sin datos {sum(r['estado']=='sin datos' for r in T)} | revisar {sum(r['estado']=='revisar' for r in T)}"]
    out += bloque("DESDE CONGELADO 7-dic 15:19 UTC (lo que cuenta)", [r for r in R if float(r["ts"]) >= CONGELADO])
    out += bloque("fuera del estudio, 5-dic -> congelado (no usado para elegir)", [r for r in R if FIN_ESTUDIO <= float(r["ts"]) < CONGELADO])
    out += bloque("periodo del estudio (<5-dic, sesgado)", [r for r in R if float(r["ts"]) < FIN_ESTUDIO])
    for r in sorted([r for r in T if float(r["ts"]) >= FIN_ESTUDIO], key=lambda r: float(r["ts"])):
        res = f"{20*float(r['res_tp2_m50']):+.1f} USD (máx x{r['max_x']})" if r["estado"] in ("medido", "revisar") else r["estado"]
        out.append(f"    {time.strftime('%m-%d %H:%M', time.gmtime(float(r['ts'])))} {r['sym']} {r['token']} | MC {float(r['mc'])/1e3:.0f}k liq/MC {r['liq_mc']} | {res} | https://dexscreener.com/solana/{r['token']}")
    open("datos/liq_mc_100_200_resumen.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): V.medir(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    if a in ("resumen", "todo"): resumen()
