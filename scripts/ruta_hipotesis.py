"""Integral 3-dic (18): relación de la RUTA de escalones con las señales/hipótesis al verlos (perfil: c1>=107, liq/MC<21, MC>=175k, c5<0,
bs5<1,4; rangos elegidos en m1 el 3-dic) y con las fuentes nuestras (A/consenso/H33/H34rt si el token aparece en esas tablas).
Pregunta: ¿los que tienen la señal suben más escalones nuevos desde que los vimos? ¿Su máximo se anuncia igual?"""
import runpy, io, contextlib, csv, statistics as st, collections, glob, os
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/ruta_escalones.py")
T = g["T"]; R = g["R"]; corte = g["corte"]
ruta = collections.defaultdict(list)
for a in R: ruta[a["tok"]].append(a)
def marcas(e):
    c1, liq, mc, c5, bs5 = e["c1"], e["liq_mc"], e["mc"], e["c5"], e["bs5"]
    return dict(c1=c1 is not None and c1 >= 107, liq=liq is not None and liq < 21, mc=mc is not None and mc >= 175000, c5=c5 is not None and c5 < 0, bs5=bs5 is not None and bs5 < 1.4)
FUENTES = {}
for nom, pat, col in (("A/consenso/H", "datos/*_sombra.tsv", None),):
    for f in glob.glob(pat):
        try:
            for r in csv.DictReader(open(f), delimiter="\t"):
                t = r.get("token") or r.get("direccion") or r.get("mint") or r.get("contrato")
                fu = os.path.basename(f).replace("_sombra.tsv", "")
                if t and fu.startswith("h"): FUENTES.setdefault(t, set()).add(fu)
        except Exception: pass
out = []; p = out.append
p(f"Tokens: {len(T)}; con ruta (2+ escalones nuevos): {len(ruta)}. Escalones nuevos subidos desde que los vimos = n_esc (0-1 = cayó enseguida).")
def nesc(e): return ruta[e["tok"]][0]["n_esc"] if e["tok"] in ruta else 0
def mult(e):   # máximo escalón alcanzado / MC al verlo (por cierre): mide la subida en %, sin el sesgo de que 10k pesa menos a MC alto
    return (ruta[e["tok"]][0]["pico"] / e["mc"]) if e["tok"] in ruta else 1
GR = [("todos (BASE sin filtro)", lambda e, m: True)] + [(f"señal {k}", (lambda e, m, k=k: m[k])) for k in ("c1", "liq", "mc", "c5", "bs5")] + \
     [("2+ señales", lambda e, m: sum(m.values()) >= 2), ("3+ señales", lambda e, m: sum(m.values()) >= 3), ("sin señales", lambda e, m: sum(m.values()) == 0),
      ("está en alguna hipótesis nuestra (sombras H/A)", lambda e, m: e["tok"] in FUENTES)]
p("OJO: 'escalones nuevos' favorece a MC alto (10k es menos % a 200k que a 30k). Por eso también: máximo escalón / MC al verlo (x1,5 y x2).")
p("Grupo | n | % sube 3+ escalones (m1 / m2) | % sube 6+ (m1 / m2) | mediana escalones | % cae enseguida | % llega a x1,5 (m1/m2) | % x2 (m1/m2)")
for nom, c in GR:
    S = [e for e in T if c(e, marcas(e))]
    if len(S) < 20: continue
    def pm(Z, x): return sum(mult(e) >= x for e in Z) / len(Z) * 100 if Z else float("nan")
    def pc(Z, k): return sum(nesc(e) >= k for e in Z) / len(Z) * 100 if Z else float("nan")
    s1 = [e for e in S if e["ts"] < corte]; s2 = [e for e in S if e["ts"] >= corte]
    p(f"  {nom:46s} | {len(S):4d} | {pc(S,3):3.0f} % ({pc(s1,3):3.0f} / {pc(s2,3):3.0f}) | {pc(S,6):3.0f} % ({pc(s1,6):3.0f} / {pc(s2,6):3.0f}) | {st.median(nesc(e) for e in S):.0f} | {100 - pc(S,2):3.0f} % | {pm(S,1.5):3.0f} % ({pm(s1,1.5):3.0f}/{pm(s2,1.5):3.0f}) | {pm(S,2):3.0f} % ({pm(s1,2):3.0f}/{pm(s2,2):3.0f})")
p(f"\nFuentes encontradas: {collections.Counter(x for s in FUENTES.values() for x in s).most_common()}")
open("datos/estudios/integral/ruta_hipotesis_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
