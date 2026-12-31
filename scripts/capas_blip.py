"""Capas Blip CONGELADAS (Fran OK 7-dic 12:03 UTC, tarjeta "Sí, congelar y medir"). Paper, solo registra y mide; NO cambiar las capas.
Universo: token Solana del escaneo (universo_escaneos + universo_ligero), PRIMERA fila con MC 50-150k y liq >= 15k. Capas en orden, sobre esa fila:
  1) edad_h <= 1   2) liq/MC 15-35 %   3) c1 >= +100 %   4) hold_chg1h >= +100 %   5) bs >= 1,5
Medición: la misma del vigilante 50-100k (velas GT 1 min 24 h, entrada = apertura de la vela siguiente, cierre sostenido de 2 velas,
TP x2 / piso -50 % con costos 6 %, 20 USD por entrada). Los cortes salieron del propio Blip (sesgo): lo que vale es lo medido DESDE el congelado.
Archivos: datos/capas_blip.tsv, datos/capas_blip_resumen.txt. Uso: python3 scripts/capas_blip.py [registrar|medir|resumen] [max_medir]"""
import csv, os, sys, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vigilante_50_100k as V
V.F = "datos/capas_blip.tsv"
CONGELADO = 1796644980  # 2026-12-07 12:03 UTC
def f(r, k):
    try: return float(r[k])
    except Exception: return None
def pasa(r, mc, lq):
    ed, c1, hc, bs = f(r, "edad_h"), f(r, "c1"), f(r, "hold_chg1h"), f(r, "bs")
    return (ed is not None and ed <= 1 and .15 <= lq / mc <= .35 and c1 is not None and c1 >= 100
            and hc is not None and hc >= 100 and bs is not None and bs >= 1.5)
def registrar():
    R = V.leer(); ya = {r["token"] for r in R}; vistos = set()
    A = collections.defaultdict(list)
    for r in csv.DictReader(open("datos/consenso_A_compras.tsv"), delimiter="\t"):
        try: A[r["token"]].append((float(r["ts"]), r["billetera"]))
        except Exception: pass
    filas = []
    for fx in ("datos/universo_escaneos.tsv", "datos/universo_ligero_1.tsv", "datos/universo_ligero.tsv"):
        if not os.path.exists(fx): continue
        for r in csv.DictReader(open(fx), delimiter="\t"):
            if r.get("cadena") != "solana": continue
            try: mc = float(r["mc"]); lq = float(r["liq"] or 0); ts = float(r["ts"])
            except Exception: continue
            filas.append((ts, mc, lq, r))
    filas.sort(key=lambda z: z[0]); n = 0
    for ts, mc, lq, r in filas:
        t = r["token"]
        if t in vistos or not (50000 <= mc <= 150000) or lq < 15000: continue
        vistos.add(t)  # solo la PRIMERA fila en rango cuenta
        if t in ya or not pasa(r, mc, lq): continue
        ya.add(t); n += 1
        d = {k: r.get(k, "") for k in V.COLS if k in r}
        d.update(ts=int(ts), token=t, pump=int(t.lower().endswith(("pump", "bonk", "moon"))), liq_mc=f"{lq/mc:.3f}",
                 A_antes=len({b for tt, b in A.get(t, []) if tt <= ts}), estado="pendiente")
        R.append(d)
    V.guardar(R); print("capas Blip: registrados nuevos", n, "| total", len(R))
def bloque(et, S):
    if not S: return [f"  {et}: n 0"]
    n = len(S); res = [float(r["res_tp2_m50"]) for r in S]; usd = [20 * x for x in res]
    s3 = sum(sorted(usd)[:-3]) if n > 3 else 0
    S2 = sorted(S, key=lambda r: float(r["ts"])); h = n // 2
    m1 = sum(20 * float(r["res_tp2_m50"]) for r in S2[:h]); m2 = sum(20 * float(r["res_tp2_m50"]) for r in S2[h:])
    return [f"  {et}: n {n} | acierto {100*sum(x > 0 for x in res)/n:.0f} % (equilibrio ~39 %) | {sum(usd):+.1f} USD | sin top3 {s3:+.1f} | "
            f"mitades {m1:+.1f} / {m2:+.1f} | llega 200k {100*sum(int(r['llega_200k']) for r in S)/n:.0f} %"]
def resumen():
    T = V.leer(); R = [r for r in T if r["estado"] == "medido"]
    out = [f"CAPAS BLIP congeladas (paper, TP x2/-50, 20 USD, 6 % costos) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | "
           f"medidos {len(R)} | pendientes {sum(r['estado']=='pendiente' for r in T)} | sin datos {sum(r['estado']=='sin datos' for r in T)} | revisar {sum(r['estado']=='revisar' for r in T)}"]
    out += bloque("DESDE CONGELADO 7-dic 12:03 UTC (lo que cuenta)", [r for r in R if float(r["ts"]) >= CONGELADO])
    out += bloque("historial antes del congelado (sesgado: cortes salieron de Blip)", [r for r in R if float(r["ts"]) < CONGELADO])
    for r in sorted([r for r in R if float(r["ts"]) >= CONGELADO], key=lambda r: float(r["ts"]))[-10:]:
        out.append(f"    {time.strftime('%m-%d %H:%M', time.gmtime(float(r['ts'])))} {r['sym']} {r['token']} | máx x{r['max_x']} | {20*float(r['res_tp2_m50']):+.1f} USD | https://dexscreener.com/solana/{r['token']}")
    open("datos/capas_blip_resumen.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): V.medir(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    if a in ("resumen", "todo"): resumen()
