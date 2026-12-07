"""Registro por PLATAFORMA Solana (Fran 7-dic 15:38 UTC: "escaneas todo lo que necesites ... ¿además de pump.fun dónde más funciona?"). Paper, solo registra y mide.
Cada hora: pools más activos (24 h por número de tx) de cada dex de lanzamiento en GeckoTerminal; registra el token la PRIMERA vez que se ve con
MC (o FDV si no hay MC) 50-200k y liq >= 15k, guardando el dex. Sesgo: 'más activos' = universo visto (igual que el escaneo), no todos los lanzamientos.
Medición: la del vigilante (velas 1 min 24 h, TP x2/-50, 6 % costos, 20 USD; llega 200k/500k). Uso: [registrar|medir|resumen|todo] [max]"""
import os, sys, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vigilante_50_100k as V
V.F = "datos/plataformas_registro.tsv"
if "dex" not in V.COLS: V.COLS = V.COLS + ["dex", "tramo"]
DEXES = ["pump-fun", "pumpswap", "meteora-dbc", "meteora-damm-v2", "meteora", "raydium-launchlab", "raydium", "bags-fm", "letsbonk-fun", "moonshot", "moonit", "boop-fun", "heaven"]
PAGINAS = 3
def registrar():
    R = V.leer(); ya = {r["token"] for r in R}; n = collections.Counter()
    for dx in DEXES:
        for pg in range(1, PAGINAS + 1):
            d = V.get(f"{V.G}/dexes/{dx}/pools?page={pg}&sort=h24_tx_count_desc"); time.sleep(2.2)
            if not d or not d.get("data"): break
            for p in d["data"]:
                a = p["attributes"]; t = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                if t in ya or t in ("So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"): continue
                try: mc = float(a.get("market_cap_usd") or a.get("fdv_usd") or 0); lq = float(a.get("reserve_in_usd") or 0)
                except Exception: continue
                if not (50000 <= mc <= 200000) or lq < 15000: continue
                ya.add(t); n[dx] += 1
                R.append(dict(ts=int(time.time()), hora_utc=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), token=t, sym=a["name"].split(" / ")[0], mc=f"{mc:.0f}", liq=f"{lq:.0f}",
                              liq_mc=f"{lq/mc:.3f}", pump=int(t.endswith(("pump", "bonk", "moon"))), fuente="gt_dex", estado="pendiente", pool=p["attributes"]["address"], dex=dx,
                              tramo="50-100k" if mc < 100000 else "100-200k"))
    V.guardar(R); print("plataformas: registrados nuevos", dict(n), "| total", len(R))
def resumen():
    T = V.leer(); R = [r for r in T if r["estado"] == "medido"]
    out = [f"PLATAFORMAS SOLANA (paper, entrada 1.ª vista a MC 50-200k liq>=15k; TP x2/-50, 20 USD, 6 % costos) | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | registrados {len(T)} | medidos {len(R)} | pendientes {sum(r['estado']=='pendiente' for r in T)}",
           "registrados por dex: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(r["dex"] for r in T).most_common())]
    G = collections.defaultdict(list)
    for r in R: G[(r["dex"], r["tramo"])].append(r)
    for (dx, tr), S in sorted(G.items(), key=lambda kv: -len(kv[1])):
        u = [20 * float(r["res_tp2_m50"]) for r in S]; n = len(u)
        out.append(f"  {dx:<18} {tr:<9} n {n:>3} | llega 200k {100*sum(int(r['llega_200k']) for r in S)/n:3.0f} % | 500k {100*sum(int(r['llega_500k']) for r in S)/n:3.0f} % | ganan {sum(v>0 for v in u)} | "
                   f"ganancias {sum(v for v in u if v>0):+.1f} | pérdidas {sum(v for v in u if v<=0):+.1f} | NETO {sum(u):+.1f} | sin top3 {sum(sorted(u)[:-3]) if n>3 else 0:+.1f}")
    open("datos/plataformas_registro_resumen.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if a in ("registrar", "todo"): registrar()
    if a in ("medir", "todo"): V.medir(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    if a in ("resumen", "todo"): resumen()
