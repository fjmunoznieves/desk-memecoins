"""¿La combinación (5 min, mejor 15 %, TP x2 piso -35 %) coincide con los ~500 que multiplicaron? Cuántos de ellos toma y cuántos cobra."""
import runpy, io, contextlib
import numpy as np
buf = io.StringIO()
with contextlib.redirect_stdout(buf): g = runpy.run_path("scripts/puntaje_auditoria.py")
INFO, s1, s2, i1, m2, thr, salida = g["INFO"], g["s1"], g["s2"], g["i1"], g["m2"], g["thr"], g["salida"]
I1 = [INFO[i] for i in i1]; I2 = [i for i, b in zip(INFO, m2) if b]
out = []
for nom, I, S in (("mitad vieja", I1, s1), ("mitad nueva", I2, s2), ("total", I1 + I2, np.concatenate([s1, s2]))):
    mult = [i for i in I if i["mult0"]]; sel = [i for i, s in zip(I, S) if s >= thr]
    selm = [i for i in sel if i["mult0"]]
    cob = [salida(i["v"], i["ent"], i["p_in"], 2.0, 0.35, True) for i in selm]
    out.append(f"{nom}: tokens {len(I)} | multiplicaron x1,5 desde verlos {len(mult)} | la combinación toma {len(sel)}, de ellos multiplicadores {len(selm)} ({len(selm)/max(len(sel),1)*100:.0f} % de lo tomado) = {len(selm)/max(len(mult),1)*100:.0f} % de los multiplicadores | de esos cobra TP x2: {sum(1 for c in cob if c[3]=='TP')}, cae al piso: {sum(1 for c in cob if c[3]=='piso')}, fin: {sum(1 for c in cob if c[3]=='fin 24 h')}")
open("datos/estudios/integral/puntaje_cobertura_3dic.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
