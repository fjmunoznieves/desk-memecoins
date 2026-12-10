"""Medición tomada de freqtrade/FreqAI (Fran OK 10-dic 00:30 UTC: "todo lo que sirva para mejorar se puede aplicar"). Paper, SOLO MIDE:
no cambia la regla W ni el modelo (congelados hasta el 20-dic).
(2) RAREZA ("dissimilarity index" de FreqAI): qué tan lejos está cada señal W de lo que el modelo vio al entrenar. Se usa la media y escala
    del entrenamiento guardadas en datos/frente_w_modelo.json: rareza = máximo |z| entre las variables con dato (sin sol/bsc ni las *_k fijas).
    Resultado de las señales medidas por tercio de rareza (cortes = terciles de los propios datos) y Robinhood aparte (≈7 % del entrenamiento).
(3) PROTECCIONES (StoplossGuard de freqtrade): por cadena, tras N pisos seguidos (por hora de salida) no se toman señales de esa cadena
    durante H horas. Variantes N/H = criterio (valores típicos de freqtrade), se reportan todas sin elegir; se decide el 20-dic.
Salida: datos/estudios/integral/w_rareza_protecciones.txt. USD = usd20 de datos/frente_w.tsv (20 USD, 6 % costos, TP x2 / piso -35 %)."""
import csv, json, math, os, collections, datetime as dt
csv.field_size_limit(10**9)
leer = lambda f: list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []
num = lambda x: (float(x) if x not in ("", None, "None", "nan") else None)
M = json.load(open("datos/frente_w_modelo.json"))
FIJAS = {"sol", "bsc", "ret_k", "max_k", "dd_k", "volmc_k", "verdes_k"}
REG = {r["token"]: r for r in leer("datos/frente_w_registro.tsv")}
S = [r for r in leer("datos/frente_w.tsv") if r["estado"] == "medido" and num(r.get("usd20")) is not None]
def rareza(x):
    zs = [(abs((num(x.get(k)) - mu) / sd), k) for k, mu, sd in zip(M["keys"], M["media"], M["escala"]) if k not in FIJAS and num(x.get(k)) is not None and sd]
    return max(zs) if zs else (0.0, "-")
def linea(nombre, filas):
    if not filas: return f"  {nombre}: n 0"
    u = sorted(float(r["usd20"]) for r in filas); g = sum(x for x in u if x > 0); p = sum(x for x in u if x <= 0)
    tp = sum(1 for r in filas if r["motivo"].startswith("TP"))
    return (f"  {nombre}: n {len(u)} | acierto {tp / len(u) * 100:.0f} % | ganancias {g:+.1f} / pérdidas {p:+.1f} | neto {g + p:+.1f} | "
            f"sin top3 {sum(u[:-3]) if len(u) > 3 else 0:+.1f}")
out = [f"RAREZA Y PROTECCIONES (ideas FreqAI; paper, solo medición, regla W congelada) | {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC",
       f"Señales W medidas {len(S)} | con variables en el registro {sum(1 for r in S if r['token'] in REG)}", "", "(2) RAREZA (máx |z| vs entrenamiento):"]
con = [(rareza(REG[r["token"]]), r) for r in S if r["token"] in REG]
if con:
    vals = sorted(z for (z, _), _ in con); t1, t2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
    out.append(f"  cortes por terciles de los datos: {t1:.1f} y {t2:.1f} (variable que más se aleja: " +
               ", ".join(f"{k} {n}" for k, n in collections.Counter(k for (_, k), _ in con).most_common(4)) + ")")
    out.append(linea("tercio normal", [r for (z, _), r in con if z < t1]))
    out.append(linea("tercio medio", [r for (z, _), r in con if t1 <= z < t2]))
    out.append(linea("tercio más raro", [r for (z, _), r in con if z >= t2]))
out.append(linea("Robinhood (≈7 % del entrenamiento)", [r for r in S if r["cadena"] == "robinhood"]))
out.append(linea("BSC + Solana", [r for r in S if r["cadena"] != "robinhood"]))
out += ["", "(3) PROTECCIONES (pausa por cadena tras N pisos seguidos, H horas; criterio):"]
def proteger(n_pisos, horas):
    tomadas = []; salt = 0
    for cad in ("bsc", "robinhood", "solana"):
        sen = sorted((r for r in S if r["cadena"] == cad), key=lambda r: int(r["ts"]))
        cerradas = []   # (hora salida, es piso) de las tomadas
        for r in sen:
            t = int(r["ts"]); prev = sorted((s, p) for s, p in cerradas if s <= t)
            racha, ultimo = 0, None
            for s, p in reversed(prev):
                if p: racha += 1; ultimo = ultimo or s
                else: break
            if racha >= n_pisos and t < ultimo + horas * 3600: salt += 1; continue
            tomadas.append(r); cerradas.append((int(float(r.get("salida") or r["ts"])), r["motivo"].startswith("piso")))
    return tomadas, salt
out.append(linea("sin protección", S))
for n, h in ((2, 6), (3, 6), (3, 12)):
    t, s = proteger(n, h); out.append(linea(f"{n} pisos -> pausa {h} h (saltadas {s})", t))
out += ["", "Lectura: solo medición; con pocos casos nada de esto es regla. Se usa en el reentrenamiento del 20-dic (plan fijado el 10-dic)."]
os.makedirs("datos/estudios/integral", exist_ok=True)
open("datos/estudios/integral/w_rareza_protecciones.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
