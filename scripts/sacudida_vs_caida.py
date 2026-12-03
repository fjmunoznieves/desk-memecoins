"""Integral 3-dic (23): SACUDIDA vs CAÍDA REAL en la ruta de los 1.610 (sombra, velas GT 1 min, series completas).
Evento = desde un máximo de cierre (ya por encima de la entrada), el cierre cae D % (D = 20 %, criterio inicial). En ese momento
(sin mirar después) se mide: cuánto había subido (máximo / entrada), minutos del máximo a la caída (velocidad), volumen/min de la caída
vs volumen/min de la subida previa, % velas verdes en la caída, tamaño de la peor vela, minutos desde la entrada, MC.
Resultado (ya sabemos qué pasó): SACUDIDA = el cierre vuelve a superar ese máximo antes de caer otro tanto (a 0,5x del máximo);
CAÍDA REAL = cae a 0,5x del máximo antes de recuperarlo. Confirmación: rebote en los 5 min siguientes (recupera la mitad de la caída).
Cortes por terciles de m1, juzgados en m2. Paper, solo estudio."""
import runpy, io, contextlib, statistics as st
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/multiplicadores_captura.py")
S = [e for e in g["TT"] if e["cob"] >= 20 or not e["viva"]]; corte = g["corte"]
D = 0.20
EV = []
for e in S:
    v = [c for c in e["v"] if c[0] >= e["t0"]]
    if len(v) < 10 or not v[1][4]: continue
    p_in = v[1][4]; techo = max(c[4] for c in v[1:]) / p_in
    mx = p_in; jmx = 1; jmin_sub = 1; usado = set()
    for j in range(2, len(v)):
        c = v[j]
        if c[4] > mx: mx = c[4]; jmx = j; continue
        if mx < 1.1 * p_in or jmx in usado or c[4] > mx * (1 - D): continue
        usado.add(jmx)
        # desenlace
        res = None
        for k in range(j + 1, len(v)):
            if v[k][4] > mx: res = "sacudida"; break
            if v[k][4] <= 0.5 * mx: res = "caida"; break
        if res is None: res = "caida"
        sub = v[max(1, jmx - 30):jmx + 1]; caida = v[jmx:j + 1]
        dur_sub = max(len(sub), 1); dur_c = max(len(caida) - 1, 1)
        reb = None
        if j + 5 < len(v):
            fondo = min(x[4] for x in v[j:j + 6]); reb = (max(x[4] for x in v[j + 1:j + 6]) - c[4]) / (mx - c[4]) if mx > c[4] else 0
        EV.append(dict(tok=e["tok"], ts=e["ts"], res=res, techo=techo, x_max=mx / p_in, min_caida=dur_c, min_desde_entrada=j - 1,
                       vol_rel=(sum(x[5] for x in caida) / dur_c) / max(sum(x[5] for x in sub) / dur_sub, 1e-9),
                       verdes=sum(x[4] > x[1] for x in caida[1:]) / dur_c * 100, peor_vela=min((x[4] / x[1] - 1) * 100 for x in caida[1:] if x[1]) if any(x[1] for x in caida[1:]) else 0,
                       mc=e["mc"] * mx / e["p0"], rebote5=reb, multiplicador=techo >= 1.5))
out = []; p = out.append
sac = [x for x in EV if x["res"] == "sacudida"]
p(f"Eventos de caída de {int(D*100)} % desde un máximo (ya sobre +10 % de la entrada): {len(EV)} en {len({x['tok'] for x in EV})} tokens | sacudidas {len(sac)} ({len(sac)/len(EV)*100:.0f} %) | caídas reales {len(EV)-len(sac)}")
M = [x for x in EV if x["multiplicador"]]
p(f"En los que multiplicaron x1,5: {len(M)} eventos, sacudidas {sum(x['res']=='sacudida' for x in M)/max(len(M),1)*100:.0f} %. En los demás: {sum(x['res']=='sacudida' for x in EV if not x['multiplicador'])/max(len(EV)-len(M),1)*100:.0f} %")
F = [("Cuánto había subido (máximo / entrada)", "x_max"), ("Minutos que tardó la caída de 20 %", "min_caida"), ("Minutos desde la entrada", "min_desde_entrada"),
     ("Volumen/min de la caída vs de la subida", "vol_rel"), ("% velas verdes durante la caída", "verdes"), ("Peor vela de la caída %", "peor_vela"),
     ("MC en el máximo", "mc"), ("Rebote en 5 min (fracción de la caída recuperada) - confirmación", "rebote5")]
p("\nVariable | mediana sacudida | mediana caída real | % sacudida por tercil bajo / medio / alto (m1 | m2) | lectura")
for nom, k in F:
    X1 = sorted(x[k] for x in EV if x["ts"] < corte and x[k] is not None)
    q1, q2 = X1[len(X1) // 3], X1[2 * len(X1) // 3]
    cel = []; tas = []
    for c in (lambda y: y < q1, lambda y: q1 <= y < q2, lambda y: y >= q2):
        r = []
        for h in (lambda x: x["ts"] < corte, lambda x: x["ts"] >= corte):
            Z = [x for x in EV if h(x) and x[k] is not None and c(x[k])]
            r.append(sum(x["res"] == "sacudida" for x in Z) / len(Z) * 100 if Z else float("nan"))
        tas.append(r); cel.append(f"{r[0]:3.0f}|{r[1]:3.0f}")
    b1 = sum(x["res"] == "sacudida" for x in EV if x["ts"] < corte) / sum(1 for x in EV if x["ts"] < corte) * 100
    b2 = sum(x["res"] == "sacudida" for x in EV if x["ts"] >= corte) / sum(1 for x in EV if x["ts"] >= corte) * 100
    lect = []
    for j, nm in ((0, f"bajo (<{q1:.3g})"), (2, f"alto (>={q2:.3g})")):
        if tas[j][0] > b1 + 5 and tas[j][1] > b2 + 5: lect.append(f"SACUDIDA si {nm}")
        if tas[j][0] < b1 - 5 and tas[j][1] < b2 - 5: lect.append(f"CAÍDA si {nm}")
    sv = [x[k] for x in sac if x[k] is not None]; cv = [x[k] for x in EV if x["res"] != "sacudida" and x[k] is not None]
    p(f"  {nom:62s} | {st.median(sv):8.3g} | {st.median(cv):8.3g} | {' / '.join(cel)} | {', '.join(lect) or 'no separa'}")
p(f"  (base % sacudida: m1 {b1:.0f} / m2 {b2:.0f})")
g2 = dict(EV=EV)
open("datos/estudios/integral/sacudida_vs_caida_3dic.txt", "w").write("\n".join(out) + "\n")
print("\n".join(out))
