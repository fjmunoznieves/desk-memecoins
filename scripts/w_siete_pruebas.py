"""Las 7 pruebas antes de arriesgar plata (Fran 10-dic 00:33 UTC compartió la guía "one-person hedge fund"; Fran 00:30 "todo lo que sirva
para mejorar se puede aplicar"). Paper, SOLO MIDE: no cambia ninguna regla; el criterio oficial del 20-dic sigue siendo el del 3-dic
(>=30 medidas, acierto >=33 %, positivo sin top3). Estas columnas son una vara extra, más dura.
Pruebas (por fila): 1) llenado vela siguiente (ya lo hace la medición: min(cierre, apertura siguiente)); 2) >= 100 operaciones;
3) positivo con costos dobles (12 % en vez de 6 %); 4) positivo en el último 30 % (por fecha); 5) positivo en >= 5 de 6 ventanas por fecha;
6) t > 3 (USD por operación); 7) Sharpe deflactado >= 0,95 corrigiendo por el número de intentos (datos/contador_intentos.txt).
Salida: datos/estudios/integral/w_siete_pruebas.txt"""
import csv, math, os, statistics as st, datetime as dt
from statistics import NormalDist
csv.field_size_limit(10**9)
leer = lambda f: list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
N_INTENTOS = int(open("datos/contador_intentos.txt").read().split()[0]) if os.path.exists("datos/contador_intentos.txt") else 100
W = sorted((r for r in leer("datos/frente_w.tsv") if r["estado"] == "medido"), key=lambda r: int(r["ts"]))
WR = sorted((r for r in leer("datos/frente_wr.tsv") if r.get("estado") == "medido"), key=lambda r: int(float(r["ts"])))
def dsr(u, n_int):
    T = len(u); sr = st.mean(u) / st.stdev(u) if st.stdev(u) else 0
    g = 0.5772; Z = NormalDist().inv_cdf
    sr0 = math.sqrt(1 / T) * ((1 - g) * Z(1 - 1 / n_int) + g * Z(1 - 1 / (n_int * math.e)))
    m = st.mean(u); s = st.pstdev(u) or 1
    g3 = sum(((x - m) / s) ** 3 for x in u) / T; g4 = sum(((x - m) / s) ** 4 for x in u) / T
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2
    return NormalDist().cdf((sr - sr0) * math.sqrt(T - 1) / math.sqrt(den)) if den > 0 else 0.0
def fila(nombre, mults):
    mults = [m for m in mults if m is not None]
    if len(mults) < 6: return f"  {nombre}: n {len(mults)} (muy pocos para las pruebas)"
    u6 = [20 * m * 0.94 - 20 for m in mults]; u12 = [20 * m * 0.88 - 20 for m in mults]; n = len(u6)
    t = st.mean(u6) / (st.stdev(u6) / math.sqrt(n)) if st.stdev(u6) else 0
    oos = sum(u6[int(n * 0.7):]); v = [sum(u6[i * n // 6:(i + 1) * n // 6]) for i in range(6)]; vp = sum(1 for x in v if x > 0)
    d = dsr(u6, N_INTENTOS)
    ok = [n >= 100, sum(u12) > 0, oos > 0, vp >= 5, t > 3, d >= 0.95]
    return (f"  {nombre}: n {n} {'✓' if ok[0] else '✗'} | costo doble {sum(u12):+.1f} {'✓' if ok[1] else '✗'} | último 30 % {oos:+.1f} {'✓' if ok[2] else '✗'} | "
            f"ventanas + {vp}/6 {'✓' if ok[3] else '✗'} | t {t:.2f} {'✓' if ok[4] else '✗'} | DSR {d:.2f} {'✓' if ok[5] else '✗'} | "
            f"pasa {sum(ok) + 1}/7 (costo normal {sum(u6):+.1f})")
out = [f"7 PRUEBAS (vara extra, paper, solo medición) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC | intentos contados {N_INTENTOS} | prueba 1 (vela siguiente) ya incluida"]
for cad in ("bsc", "robinhood", "solana"):
    out.append(fila(f"W {cad}", [num(r["mult"]) for r in W if r["cadena"] == cad]))
out.append(fila("W total", [num(r["mult"]) for r in W]))
out.append(fila("W-3 BSC (mitad x2 + trail 30)", [num(r.get("mult_b")) for r in W if r["cadena"] == "bsc"]))
out.append(fila("W-4 RH (TP x2 / piso -50)", [num(r.get("mult_c")) for r in W if r["cadena"] == "robinhood"]))
out.append(fila("W-R (reevaluación)", [num(r.get("mult")) for r in WR]))
out.append("Una fila 'pasa' solo con 7/7. Sharpe deflactado (Bailey y López de Prado): probabilidad de que el resultado no sea el mejor de N intentos al azar.")
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/w_siete_pruebas.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
