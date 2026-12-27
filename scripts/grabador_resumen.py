"""Resumen del grabador Solana (Fran 4-dic 18:24 UTC: "muéstrame resultados cada hora, solo para ver si funciona"). Paper, solo lectura.
Lee el último turno guardado en la rama datos-solana-min (git fetch) y resume: tokens nacidos, trades, cortes, cobertura por servidor y
cuántos tokens hicieron x2 desde su PRIMER trade grabado (precio de trades, no de velas). No es señal: es control de que el grabador funciona."""
import subprocess, json, gzip, glob, os, sys, collections
D = "/tmp/rama_solana"
import datetime as _dt   # 27-dic: clon PARCIAL (antes clonaba toda la rama, ~20 GB por hora y llenaba el disco): solo turnos + hoy + ayer
_hoy = _dt.datetime.utcnow(); _dias = " ".join(f"solana_min/{(_hoy - _dt.timedelta(days=k)).strftime('%Y-%m-%d')}" for k in (0, 1))
subprocess.run(f"rm -rf {D} && git clone -q --depth 1 --filter=blob:none --sparse --branch datos-solana-min $(git remote get-url origin) {D} && git -C {D} sparse-checkout set solana_min/turnos {_dias}", shell=True, check=True)
T = sorted(glob.glob(f"{D}/solana_min/turnos/*.json"))
if not T: print("Grabador: sin turnos guardados todavía"); sys.exit()
t = json.load(open(T[-1])); turno = os.path.basename(T[-1])[:-5]
fecha, hhmm, et = turno.split("_")[0], turno.split("_")[1], turno.split("_")[2]
import datetime as _dt   # el turno puede cruzar medianoche (5-dic): su día y el siguiente
_sig = (_dt.date.fromisoformat(fecha) + _dt.timedelta(days=1)).isoformat()
# 6-dic: solo horas >= inicio del turno (antes mezclaba el turno de igual nombre del día anterior que cruzó medianoche: 00_h22/01_h22)
F = sorted([f for f in glob.glob(f"{D}/solana_min/{fecha}/*_{et}.jsonl.gz") if int(os.path.basename(f)[:2]) >= int(hhmm[:2])]
           + glob.glob(f"{D}/solana_min/{_sig}/0[0-1]_{et}.jsonl.gz"))
E = [json.loads(l) for f in F for l in gzip.open(f, "rt")]
cre = {e["mint"]: e for e in E if e.get("txType") == "create"}
tr = collections.defaultdict(list)
for e in E:
    if e.get("txType") in ("buy", "sell") and e.get("precio"): tr[e["mint"]].append(e)
x2 = []
for m, L in tr.items():
    L.sort(key=lambda e: e["t"]); p0 = L[0]["precio"]; mx = max(e["precio"] for e in L); ult = L[-1]["precio"]
    if p0 and mx / p0 >= 2: x2.append((mx / p0, ult / p0, m, cre.get(m, {}).get("symbol", "?"), len(L)))
x2.sort(reverse=True)
cortes = sum(v for k, v in t.items() if k.startswith("reconexiones"))
srv = {k[8:]: v for k, v in t.items() if k.startswith("logs_tx_")}
print(f"Grabador Solana (turno {et}, {fecha} {hhmm[:2]}:{hhmm[2:]} UTC, {t.get('minutos')} min): nacidos {t.get('create', 0)} | con trades {len(tr)} | "
      f"trades {t.get('trades', 0)} | migraciones {t.get('migrate', 0)} | cortes {cortes} | tx por servidor {srv} | x2 desde el 1.er trade {len(x2)}")
for mx, ul, m, sym, n in x2[:3]:
    print(f"  {sym} | solana | {m} | pico x{mx:.1f}, al cierre x{ul:.2f} | {n} trades | https://dexscreener.com/solana/{m}")
