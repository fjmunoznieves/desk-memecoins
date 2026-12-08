"""Meteora DBC / Raydium LaunchLab: ¿qué son las 'migraciones' del grabador de plataformas? (revisión 8-dic: 1.586 migra vs 1.793 nace en
~21 h, imposible si fueran graduaciones como pump.fun). Consulta GT tokens/multi (30 por llamada) para AMBOS mints de cada evento migra y
guarda nombre, FDV, reserva y fecha. Salida: datos/estudios/plat/migraciones_gt.tsv y resumen en datos/estudios/plat/migraciones_gt.txt"""
import subprocess, gzip, json, time, urllib.request, collections
fs = [l for l in subprocess.run(["git", "ls-tree", "-r", "--name-only", "FETCH_HEAD"], capture_output=True, text=True).stdout.split() if l.startswith("plat_min/2026") and l.endswith(".gz")]
EV = {}; NACE = collections.Counter()
for f in fs:
    try: t = gzip.decompress(subprocess.run(["git", "show", f"FETCH_HEAD:{f}"], capture_output=True).stdout).decode()
    except Exception: continue
    for l in t.splitlines():
        try: d = json.loads(l)
        except Exception: continue
        if d.get("tipo") == "nace" and d.get("mints"): NACE.update(d["mints"])  # se cuentan abajo: un mint en >=3 nacimientos es la cotización
        if d.get("tipo") == "migra" and d.get("mints"):
            ms = [m for m in d["mints"] if d.get("pre") is None or m in d["pre"]]  # fuera el mint LP que nace en la migración (si hay 'pre')
            EV.setdefault(d["sig"], (d["plat"], d["t"], ms))
SOLM = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
# arreglo 8-dic: un mint que aparece en >=3 migraciones es la moneda de cotización (USD1, STONK...) y no el token graduado
_frec = collections.Counter(m for p, t, ms in EV.values() for m in set(ms))
SOLM |= {m for m, k in _frec.items() if k >= 3}
NACE = {m for m, k in NACE.items() if k < 3}
# el token graduado tiene que haber nacido en la plataforma: si el evento trae un mint visto al nacer, solo ese cuenta
EV = {sig: (p, t, [m for m in ms if m in NACE] or ms, any(m in NACE for m in ms)) for sig, (p, t, ms) in EV.items()}
mints = sorted({m for p, t, ms, _ in EV.values() for m in ms if m not in SOLM})
INFO = {}
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk", "Accept": "application/json"}), timeout=30))
        except Exception: time.sleep(6 * (i + 1))
for i in range(0, len(mints), 30):
    g = get("https://api.geckoterminal.com/api/v2/networks/solana/tokens/multi/" + ",".join(mints[i:i + 30])) or {}
    for x in g.get("data", []):
        a = x["attributes"]; INFO[a["address"]] = (a.get("name") or "", a.get("symbol") or "", float(a.get("fdv_usd") or 0), float(a.get("total_reserve_in_usd") or 0), float((a.get("volume_usd") or {}).get("h24") or 0))
    time.sleep(2.2)
filas = []
for sig, (p, t, ms, nac) in EV.items():
    best = max((INFO.get(m, ("", "", 0, 0, 0)) + (m,) for m in ms if m not in SOLM), key=lambda z: z[2], default=None)
    if best: filas.append((p, t, best[5], best[0], best[1], best[2], best[3], best[4], nac))
with open("datos/estudios/plat/migraciones_gt.tsv", "w") as f:
    f.write("plat\tt\tmint\tnombre\tsimbolo\tfdv_usd\treserva_usd\tvol24\tnacio_grabado\n")
    for r in filas: f.write("\t".join(str(x) for x in r) + "\n")
O = [f"Migraciones grabador plataformas: eventos {len(EV)} | mints consultados {len(mints)} | con datos GT {len(INFO)}"]
for p in ("meteora_dbc", "raydium_launchlab"):
    L = [r for r in filas if r[0] == p]
    if not L: continue
    c = collections.Counter("sin GT / 0" if r[5] <= 0 else "<1k" if r[5] < 1e3 else "1k-10k" if r[5] < 1e4 else "10k-50k" if r[5] < 5e4 else "50k-100k" if r[5] < 1e5 else "100k-1M" if r[5] < 1e6 else ">=1M" for r in L)
    O.append(f"{p}: {len(L)} (nacidos en el grabador {sum(r[8] for r in L)}; el resto nació antes del 7-dic y el mint puede ser dudoso) | FDV hoy: " + ", ".join(f"{k} {c[k]}" for k in ("sin GT / 0", "<1k", "1k-10k", "10k-50k", "50k-100k", "100k-1M", ">=1M")))
    for r in sorted(L, key=lambda r: -r[5])[:8]: O.append(f"   {r[4]} | solana | {r[2]} | FDV {r[5]:,.0f} | reserva {r[6]:,.0f} | vol24 {r[7]:,.0f} | https://dexscreener.com/solana/{r[2]}")
open("datos/estudios/plat/migraciones_gt.txt", "w").write("\n".join(O) + "\n"); print("\n".join(O))
