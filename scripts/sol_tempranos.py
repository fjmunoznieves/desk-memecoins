"""Solana pump.fun: compradores tempranos y creador que vende (ideas GitHub ronda 7-8: QakerOat/pumpfun, Astragen-Net/sprout), sobre grabador 4-27 dic.
Por cada mint con 'create' grabado: nb40 = compradores distintos (sin el creador) en los primeros 40 s; dev5 = el creador vendió en los primeros 5 s;
nb60 = compradores distintos en 60 s. ENTRADA (demora realista del bot): precio de la 1.ª operación >= 60 s después del create.
Salidas medidas: A = TP x2 / piso -50 % / 24 h; B = TP x1,2 / piso -50 % / 24 h (mejor salida de pumpfun-data). Sin operaciones después: último precio.
Solo escribe la tabla; el umbral se aprende en 4-14 dic y se prueba en 15-21 y 22-27 (análisis aparte, con control al azar)."""
import gzip, os, subprocess, collections
try:
    import orjson; loads = orjson.loads
except Exception:
    import json; loads = json.loads
RAMA = os.environ.get("RAMA", "/tmp/rama_solana"); SAL = "datos/estudios/fran23"
DIAS = [f"2026-12-{d:02d}" for d in range(4, 28)]
M = {}   # mint -> estado
os.makedirs(SAL, exist_ok=True); out = open(f"{SAL}/sol_tempranos.tsv", "w")
out.write("mint\tt_create\tnb40\tnb60\tdev5\tdev_vende60\tp_ent\tmultA\tmotA\tmultB\tmotB\n")
def cerrar(m, s):
    if s.get("p0"):
        for k in "AB":
            if s.get("mult" + k) is None: s["mult" + k] = s["ult"] / s["p0"]; s["mot" + k] = "ultimo"
        out.write(f'{m}\t{s["tc"]:.1f}\t{len(s["b40"])}\t{len(s["b60"])}\t{int(s["dev5"])}\t{int(s["dev60"])}\t{s["p0"]:.4g}\t{s["multA"]:.4f}\t{s["motA"]}\t{s["multB"]:.4f}\t{s["motB"]}\n')
def op(t, m, w, tipo, p):
    if tipo == "create":
        M[m] = dict(tc=t, dev=w, b40=set(), b60=set(), dev5=False, dev60=False, p0=None, ult=None, t0=None, multA=None, multB=None); return
    s = M.get(m)
    if s is None: return
    dt = t - s["tc"]
    if p: s["ult"] = p
    if tipo == "buy" and w != s["dev"]:
        if dt <= 40: s["b40"].add(w)
        if dt <= 60: s["b60"].add(w)
    if tipo == "sell" and w == s["dev"]:
        if dt <= 5: s["dev5"] = True
        if dt <= 60: s["dev60"] = True
    if not p: return
    if s["p0"] is None:
        if dt >= 60: s["p0"] = p; s["t0"] = t
        return
    for k, tp in (("A", 2.0), ("B", 1.2)):
        if s["mult" + k] is not None: continue
        if t > s["t0"] + 86400: s["mult" + k] = p / s["p0"]; s["mot" + k] = "24h"
        elif p >= tp * s["p0"]: s["mult" + k] = tp; s["mot" + k] = "tp"
        elif p <= 0.5 * s["p0"]: s["mult" + k] = p / s["p0"]; s["mot" + k] = "piso"
    if s["multA"] is not None and s["multB"] is not None: cerrar(m, s); del M[m]
for dia in DIAS:
    if not os.environ.get("LOCAL"):
        subprocess.run(["git", "-C", RAMA, "sparse-checkout", "set", f"solana_min/{dia}"], check=False)
    d = f"{RAMA}/solana_min/{dia}"; fs = sorted(os.listdir(d)) if os.path.isdir(d) else []
    print(dia, len(fs), "archivos", len(M), flush=True)
    for f in fs:
        if not f.endswith(".jsonl.gz"): continue
        filas = []
        try:
            for l in gzip.open(f"{d}/{f}", "rb"):
                if b'"txType":"buy"' in l: tp = "buy"
                elif b'"txType":"sell"' in l: tp = "sell"
                elif b'"txType":"create"' in l: tp = "create"
                else: continue
                try: x = loads(l)
                except Exception: continue
                if not x.get("t") or not x.get("mint"): continue
                w = x.get("traderPublicKey") if tp == "create" else x.get("trader")
                filas.append((float(x["t"]), 0 if tp == "create" else 1, x["mint"], w, tp, float(x.get("precio") or 0)))
        except Exception as e: print("error", f, e)
        filas.sort()
        for t, _, m, w, tp, p in filas: op(t, m, w, tp, p)
        if filas:   # mints sin operaciones 24 h tras la entrada (o 2 días sin entrar): cerrar
            now = filas[-1][0]
            for m in [m for m, s in M.items() if (s["t0"] and now > s["t0"] + 86400) or (not s["t0"] and now > s["tc"] + 172800)]:
                cerrar(m, M[m]); del M[m]
for m, s in list(M.items()): cerrar(m, s)
out.close(); print("listo")
