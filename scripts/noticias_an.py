# Análisis del estudio de noticias (Fran 2-dic 14:31): ¿hay pico de atención (Wikipedia, GDELT) antes del pool en G vs C?
# Pico = vistas/volumen de pool-3..pool superan 3x la mediana de pool-30..pool-7 (wiki) o pool-14..pool-4 (gdelt). Criterio de
# pico (3x) es CRITERIO; se reporta también sin umbral (razón mediana).
import json, glob, statistics as st, datetime as dt
R = [json.loads(l) for f in glob.glob("datos/estudios/noticias/noticias_*.jsonl") for l in open(f)]
def serie(d):  # dict fecha->valor
    return {k[:8].replace("-", ""): float(v or 0) for k, v in (d or {}).items()}
def razon(s, dia, base, cerca):
    d0 = dt.date.fromisoformat(dia)
    f = lambda a: [s.get((d0 + dt.timedelta(days=i)).strftime("%Y%m%d"), 0) for i in a]
    b = [x for x in f(base)]; c = f(cerca)
    mb = st.median(b) if b else 0
    return (max(c) + 1) / (mb + 1)
out = [f"Tokens: {len(R)} (G {sum(r['g']=='G' for r in R)}, C {sum(r['g']=='C' for r in R)})"]
for fuente, base, cerca in (("wiki", range(-30, -6), range(-3, 1)), ("gdelt", range(-14, -3), range(-3, 1))):
    for g in "GC":
        rs = [r for r in R if r["g"] == g]
        con = [r for r in rs if r.get(fuente)]
        xs = []
        for r in con:
            s = serie(r[fuente]["vistas"] if fuente == "wiki" else r[fuente])
            if s: xs.append(razon(s, r["dia_pool"], base, cerca))
        p = sum(x >= 3 for x in xs)
        out.append(f"{fuente} {g}: con dato {len(con)}/{len(rs)} | con serie {len(xs)} | razón mediana {st.median(xs) if xs else float('nan'):.2f} | pico >=3x {p} ({100*p/max(1,len(xs)):.0f}% de los con serie; {100*p/max(1,len(rs)):.1f}% del total)")
print("\n".join(out)); open("datos/estudios/noticias/resultado_2dic.txt", "w").write("\n".join(out) + "\n")
