"""RSI y MACD (Fran 25-nov 09:06 UTC: "¿estás midiendo RSI o MACD en las antiguas como en las nuevas?"; nunca se midió, revisión 8-dic).
Universo SIN sesgo: Z (mig180, 180 días al azar) + M (migraciones del grabador), velas GT 1 min desde la migración (vivos y muertos).
Indicadores clásicos SIN optimizar (parámetros de manual): RSI 14, MACD 12/26/9 sobre cierres de 1 min.
Señales (una entrada por token y señal: la primera desde el minuto 3, con MC < 0,5M):
  RSI sube de 30 (rebote de sobreventa) | RSI sube de 50 | RSI pasa 70 (impulso) | MACD cruza su señal bajo 0 | MACD cruza su señal sobre 0
  | RSI sube de 30 Y MACD cruza (en 5 min) ; BASE sin filtro = entrar en el minuto 10 en todos.
Entrada apertura de la vela siguiente. Salidas: TP x2 / piso -50 y TP x1,5 / piso -25 sobre cierres, llenado min(cierre, apertura siguiente).
Costos 6 % y 2 %. 20 USD. Mitades por fecha de migración, sin top3. Salida: datos/estudios/integral/solana_rsi_macd.txt"""
import os
os.environ.setdefault("UNIV", "ZM"); os.environ.setdefault("SALIDA", "/dev/null")
src = open("scripts/solana_vida_patron.py").read()
exec(src[src.index("import gzip"):src.index("# 1) Descriptivo")])
import numpy as np, time
T = [s for s in T if s["u"] in "ZM"]
O = []
def q(*z): O.append(" ".join(str(y) for y in z)); print(*z, flush=True)
def ema(x, n):
    a = 2 / (n + 1); y = np.empty_like(x); y[0] = x[0]
    for i in range(1, len(x)): y[i] = a * x[i] + (1 - a) * y[i - 1]
    return y
def rsi(c, n=14):
    d = np.diff(c, prepend=c[0]); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = ema(up, 2 * n - 1); ad = ema(dn, 2 * n - 1)  # Wilder = EMA con alfa 1/n
    r = 100 - 100 / (1 + au / np.maximum(ad, 1e-18)); r[:n] = np.nan; return r
def sim(o, c, k, tp, fl, cost):
    if k + 1 >= len(c): return None
    e = o[k + 1]
    if not e or e <= 0: return None
    for j in range(k + 1, len(c)):
        if c[j] >= tp * e: return tp - 1 - cost
        if c[j] <= fl * e:
            f = min(c[j], o[j + 1]) if j + 1 < len(c) else c[j]; return f / e - 1 - cost
    return c[-1] / e - 1 - cost
SEN = ["BASE sin filtro (minuto 10)", "RSI sube de 30", "RSI sube de 50", "RSI pasa 70", "MACD cruza señal bajo 0", "MACD cruza señal sobre 0", "RSI sube de 30 + MACD cruza (5 min)"]
E = {s: [] for s in SEN}
for s in T:
    ts, c, o, mc = s["ts"], np.asarray(s["c"], float), np.asarray(s["o"], float), np.asarray(s["mc"], float)
    if len(c) < 40: continue
    R = rsi(c); m = ema(c, 12) - ema(c, 26); sg = ema(m, 9)
    cr = np.zeros(len(c), bool); cr[1:] = (m[1:] > sg[1:]) & (m[:-1] <= sg[:-1]); cr[:26] = False
    ok = (np.arange(len(c)) >= 3) & (mc < 0.5)
    r30 = np.zeros(len(c), bool); r30[1:] = (R[1:] > 30) & (R[:-1] <= 30)
    r50 = np.zeros(len(c), bool); r50[1:] = (R[1:] > 50) & (R[:-1] <= 50)
    r70 = np.zeros(len(c), bool); r70[1:] = (R[1:] > 70) & (R[:-1] <= 70)
    cr5 = np.array([cr[max(0, i - 5):i + 1].any() for i in range(len(c))])
    k10 = int(np.searchsorted(ts, ts[0] + 600, side="right")) - 1
    sen = {SEN[0]: [k10] if 0 <= k10 and mc[k10] < 0.5 else [], SEN[1]: np.flatnonzero(r30 & ok), SEN[2]: np.flatnonzero(r50 & ok), SEN[3]: np.flatnonzero(r70 & ok),
           SEN[4]: np.flatnonzero(cr & (m < 0) & ok), SEN[5]: np.flatnonzero(cr & (m > 0) & ok), SEN[6]: np.flatnonzero(r30 & cr5 & ok)}
    for n, ks in sen.items():
        if len(ks):
            k = int(ks[0]); E[n].append(dict(tok=s["tok"], t0=ts[0], u=s["u"], r={(tp, fl, cs): sim(o, c, k, tp, fl, cs) for tp, fl in ((2, .5), (1.5, .75)) for cs in (.06, .02)}))
fechas = sorted({x["t0"] for L in E.values() for x in L}); corte = fechas[len(fechas) // 2]
q(f"RSI 14 / MACD 12-26-9 en velas 1 min | universo SIN sesgo Z+M | tokens con >=40 velas {sum(1 for s in T if len(s['c']) >= 40)}")
q(f"Mitades por fecha de migración: 1.ª < {time.strftime('%Y-%m-%d', time.gmtime(corte))} <= 2.ª | 20 USD por entrada | ★ = neto > 0 en ambas mitades y sin top3 > 0")
for (tp, fl) in ((2, .5), (1.5, .75)):
    for cs in (.06, .02):
        q(""); q(f"--- TP x{tp} / piso -{round((1-fl)*100)} % | costos {cs*100:.0f} % ---")
        for n in SEN:
            L = [x for x in E[n] if x["r"][(tp, fl, cs)] is not None]
            if not L: continue
            v = [20 * x["r"][(tp, fl, cs)] for x in L]; g = [a for a in v if a > 0]; p = [a for a in v if a <= 0]
            s3 = sum(sorted(v)[:-3]); a = sum(20 * x["r"][(tp, fl, cs)] for x in L if x["t0"] < corte); b = sum(v) - a
            st_ = "★" if a > 0 and b > 0 and s3 > 0 else " "
            q(f" {st_} {n:38s} n {len(L):5d} | ganan {len(g)} {sum(g):+.0f} / pierden {len(p)} {sum(p):+.0f} | neto {sum(v):+.0f} | sin top3 {s3:+.0f} | mitades {a:+.0f}/{b:+.0f} | acierto {len(g)/len(L)*100:.0f} %")
open("datos/estudios/integral/solana_rsi_macd.txt", "w").write("\n".join(O) + "\n")
