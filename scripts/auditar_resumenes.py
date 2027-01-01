"""1-ene-2027 (lista 144 #4 y #16): revisa TODOS los resúmenes de datos/ y datos/estudios/ y marca cada línea que da una
cifra en USD ("neto") sin decir cómo trató los rugs (rug / -20), sin "sin top3" o sin mitades/días. Es el control medible de
la regla "rugs en -20, sin top3, mitades por fecha" (instrucciones #12, #40). No cambia nada: solo lista.
Salida: datos/auditoria_resumenes.txt"""
import glob, os, re, time
A = sorted(set(glob.glob("datos/*resumen*.txt") + glob.glob("datos/estudios/**/*resumen*.txt", recursive=True)))
out = []; tot = dict(archivos=0, lineas_neto=0, sin_rug=0, sin_top3=0, sin_mitad=0)
for f in A:
    try: L = open(f, encoding="utf-8", errors="replace").read().splitlines()
    except Exception: continue
    tot["archivos"] += 1
    txt = "\n".join(L).lower()
    rug_archivo = ("rug" in txt) or ("-20" in txt)
    malas = []
    for i, l in enumerate(L, 1):
        ll = l.lower()
        if not re.search(r"\bneto\b", ll): continue
        tot["lineas_neto"] += 1
        f_rug = ("rug" in ll) or ("-20" in ll) or rug_archivo
        f_t3 = ("top3" in ll) or ("top 3" in ll) or ("sin los 3" in ll)
        f_mi = ("mitad" in ll) or ("días +" in ll) or ("dias +" in ll) or ("por día" in ll) or bool(re.search(r"\d+-\d+ (nov|dic|ene)", ll))
        tot["sin_rug"] += not f_rug; tot["sin_top3"] += not f_t3; tot["sin_mitad"] += not f_mi
        falta = [n for n, ok in (("rugs", f_rug), ("sin top3", f_t3), ("mitades/días", f_mi)) if not ok]
        if falta: malas.append(f"   l.{i} falta {', '.join(falta)}: {l.strip()[:150]}")
    if malas: out.append(f"{f} ({len(malas)} líneas)"); out += malas[:6] + (["   ..."] if len(malas) > 6 else [])
cab = [f"AUDITORÍA DE RESÚMENES | {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} | archivos {tot['archivos']} | líneas con neto {tot['lineas_neto']}",
       f"líneas sin mención de rugs (ni en el archivo) {tot['sin_rug']} | sin 'sin top3' {tot['sin_top3']} | sin mitades o días {tot['sin_mitad']}",
       "Regla: toda cifra lleva rugs en -20, sin top3 y mitades por fecha; las líneas de abajo NO cumplen y no deben citarse solas.", ""]
os.makedirs("datos", exist_ok=True)
open("datos/auditoria_resumenes.txt", "w").write("\n".join(cab + out) + "\n"); print("\n".join(cab + out[:40]))
