# PHVA diario (Fran 1-ene: "la actualización solo cambia la fecha"): anota cada día, por cada regla vigente,
# el ÚLTIMO resultado medido, leído de los resúmenes que ya escriben los procesos en papel.
# - datos/phva_diario.tsv: una fila por regla y día (se reemplazan las filas del mismo día si corre dos veces)
# - datos/phva_registro.tsv: columna 'ultimo_medido' por hipótesis (id) con el dato del día o SIN DATO FRESCO
# Si el resumen tiene más de 26 h, NO se copia su número: se anota "SIN DATO FRESCO".
# Solo lee archivos del repo; no cambia ninguna regla.
import csv, glob, os, re, datetime as D
csv.field_size_limit(10**9)
AHORA = D.datetime.fromisoformat(os.environ["PHVA_AHORA"]) if os.environ.get("PHVA_AHORA") else D.datetime.now(D.UTC);  # PHVA_AHORA solo para probar
HOY = AHORA.strftime("%Y-%m-%d"); MAX_H = 26
NUM = r"([+-]?\d+(?:\.\d+)?)"

def ultimo_medicion_w():
    fs = sorted(glob.glob("datos/estudios/medicion_w/medicion_*.txt"))
    return fs[-1] if fs else "datos/estudios/medicion_w/medicion_NO_HAY.txt"

# (id PHVA, regla, archivo, texto que identifica la línea, extras)
# extras: n_re = regex de n en todo el archivo; tsv = (archivo, col estado, valor cerrada, col usd) para sin top3
REGLAS = [
    (1,  "RH minuto 1 (regla)",                 "datos/rh_min1_resumen.txt", "señales ", dict(n_re=r"cerradas (\d+)", tsv=("datos/rh_min1_papel.tsv","estado","cerrada","usd20"))),
    (2,  "BSC minuto 1 honestos (regla)",       "datos/bsc_min1_resumen.txt", "señales ", dict(n_re=r"cerradas (\d+)", tsv=("datos/bsc_min1_papel.tsv","estado","cerrada","usd20"))),
    (2,  "BSC minuto 1 sombra filtro + salida 6 min", "datos/bsc_min1_resumen.txt", "filtro + salida a 6 min", dict(barras=True)),
    (3,  "BSC vol15 TP x5 sin piso (sombra)",   "datos/sombra_bsc_vol15_resumen.txt", "TP x5 sin piso", {}),
    (4,  "Perfil grandes RH (sombra)",          "datos/sombra_perfil_rh_resumen.txt", "acierto ", dict(n_re=r"medidas (\d+)")),
    (5,  "Papel compradores OFICIAL",           "datos/papel_compradores_resumen.txt", "OFICIAL desde congelado", {}),
    (5,  "Papel compradores EN VIVO 5 min",     "datos/papel_compradores_resumen.txt", "EN VIVO cada 5 min", {}),
    (10, "Copia RH limpios (OFICIAL)",          "datos/rh_copia_vivo_resumen.txt", "OFICIAL contratos limpios", {}),
    (10, "Copia RH >=50 USD (sombra PHVA 27-dic)", "datos/rh_copia_vivo_resumen.txt", "SOMBRA PHVA 27-dic", {}),
    (29, "Regla W (frente W congelada)",        "datos/frente_w_resumen.txt", "Acierto (TP x2)", dict(n_re=r"Acierto \(TP x2\) \d+/(\d+)", neto_re=r"suma 20 USD c/u "+NUM)),
    (29, "Regla W medición toda la población: tomadas", "MEDICION_W", "  Tomadas (puntaje", dict(seccion="[TODAS]", n_lin=r"\): (\d+), W", neto_re=r"W \d+, "+NUM+r" USD \| NO")),
    (30, "W-R BSC (salida W-3)",                "datos/frente_wr_resumen.txt", "  bsc: n", {}),
    (30, "W-R Robinhood (salida W-4)",          "datos/frente_wr_resumen.txt", "  robinhood: n", {}),
    (30, "W-R RH limpia EN VIVO (sombra)",      "datos/wr_rh_sombra_resumen.txt", "EN VIVO desde", {}),
    (30, "W-R BSC ejecución simulada REAL ESTIMADO", "datos/ejec_sim_bsc_resumen.txt", "Todas (con rugs)", dict(despues="REAL ESTIMADO", neto_re=r"^\s*"+NUM)),
    (33, "liq>MC 100-200k Solana (congelada)",  "datos/liq_mc_100_200_resumen.txt", "DESDE CONGELADO", {}),
    (34, "Vigilante 50-100k Solana (base)",     "datos/vigilante_50_100k_resumen.txt", "  todos: n", dict(neto_re=r"BASE sin filtro TP x2/-50: "+NUM)),
    (None, "W5 sombra solana",                  "datos/w5_sombra_resumen.txt", "solana: cerradas", {}),
    (None, "W5 sombra bsc",                     "datos/w5_sombra_resumen.txt", "bsc: cerradas", {}),
    (None, "W5 sombra robinhood",               "datos/w5_sombra_resumen.txt", "robinhood: cerradas", {}),
    (None, "Capas Blip Solana (congelada)",     "datos/capas_blip_resumen.txt", "DESDE CONGELADO", dict(neto_re=r"\| "+NUM+r" USD \|")),
]

def fecha_archivo(txt):
    for l in txt.splitlines()[:3]:
        m = re.search(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", l)
        if m: return D.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=D.UTC), l.strip()
    return None, ""

def buscar(rx, s):
    if not rx: return ""
    m = re.search(rx, s, re.I)
    return m.group(1) if m else ""

def sin_top3_tsv(f, ce, vc, cu):
    u = []
    for r in csv.DictReader(open(f), delimiter="\t"):
        if r.get(ce) != vc: continue
        try: u.append(float(r[cu]))
        except (TypeError, ValueError): u.append(-20.0)   # cerrada sin valor = peor caso
    s = sorted(u)
    return len(u), round(sum(u), 2), round(sum(s[:-3]), 2)

reg = list(csv.DictReader(open("datos/phva_registro.tsv"), delimiter="\t"))
estado_id = {r["id"]: r["estado"] for r in reg}
filas = []
for id_, regla, f, clave, ex in REGLAS:
    if f == "MEDICION_W": f = ultimo_medicion_w()
    fila = dict(fecha=HOY, id_phva="" if id_ is None else id_, regla=regla, n="", ganancias="", perdidas="", neto_usd="", sin_top3="",
                fuente=f, actualizado="", estado="", nota="")
    e = estado_id.get(str(id_), "")
    fila["estado"] = ("descartada" if re.search(r"cerrad|descartad", e) else "sigue") + (f" ({e})" if e else " (sombra sin id PHVA)")
    if not os.path.exists(f):
        fila.update(nota="SIN DATO FRESCO: no existe el archivo"); filas.append(fila); continue
    txt = open(f, encoding="utf-8", errors="replace").read()
    fa, lin0 = fecha_archivo(txt)
    fila["actualizado"] = fa.strftime("%Y-%m-%d %H:%M UTC") if fa else "sin fecha en el archivo"
    if fa is None or (AHORA - fa).total_seconds() > MAX_H*3600:
        edad = f"{(AHORA-fa).total_seconds()/3600:.0f} h" if fa else "sin fecha"
        fila["nota"] = f"SIN DATO FRESCO (resumen de hace {edad}; no se copia el número viejo)"
        filas.append(fila); continue
    cuerpo = txt
    if ex.get("seccion") and ex["seccion"] in txt: cuerpo = txt[txt.index(ex["seccion"]):]
    lin = next((l for l in cuerpo.splitlines() if l.lstrip().startswith(clave.strip())), None)
    if lin is None:
        fila["nota"] = f"línea '{clave.strip()}' no encontrada en el resumen"; filas.append(fila); continue
    s = lin.split(ex["despues"], 1)[1] if ex.get("despues") and ex["despues"] in lin else lin
    fila["n"] = buscar(ex["n_re"], txt) if ex.get("n_re") else buscar(ex["n_lin"], lin) if ex.get("n_lin") else (buscar(r"\bn ?(\d+)", lin) or buscar(r"cerradas (\d+)", lin))
    fila["ganancias"] = buscar(r"ganancias "+NUM, s) or buscar(r"ganan \d+ "+NUM, s) or buscar(r"gana "+NUM, s) or (buscar(r"\| "+NUM+r" / [+-]", s) if ex.get("barras") else "")
    fila["perdidas"] = buscar(r"pérdidas "+NUM, s) or buscar(r"pierden \d+ "+NUM, s) or buscar(r"pierde "+NUM, s) or (buscar(r" / "+NUM+r" \|", s) if ex.get("barras") else "")
    fila["neto_usd"] = buscar(ex["neto_re"], s) if ex.get("neto_re") else buscar(r"neto "+NUM, s)
    fila["sin_top3"] = buscar(r"sin top3 "+NUM, s)
    if ex.get("tsv") and os.path.exists(ex["tsv"][0]):
        n, neto, s3 = sin_top3_tsv(*ex["tsv"])
        fila["sin_top3"] = f"{s3:+.2f}"
        fila["nota"] = f"sin top3 calculado de {ex['tsv'][0]} (cerradas {n}, neto {neto:+.2f})"
        if fila["neto_usd"] and abs(float(fila["neto_usd"]) - neto) > 1: fila["nota"] += " | OJO: neto del tsv distinto al del resumen (el tsv cambió después del resumen)"
    if not fila["sin_top3"] and not fila["nota"]: fila["nota"] = "el resumen no trae sin top3"
    fila["fuente"] = f"{f} | línea: {lin.strip()[:160]}"
    filas.append(fila)

COLS = ["fecha","id_phva","regla","n","ganancias","perdidas","neto_usd","sin_top3","fuente","actualizado","estado","nota"]
OUT = "datos/phva_diario.tsv"
viejas = [r for r in csv.DictReader(open(OUT), delimiter="\t")] if os.path.exists(OUT) else []
viejas = [r for r in viejas if r["fecha"] != HOY]
with open(OUT, "w", newline="") as fo:
    w = csv.DictWriter(fo, COLS, delimiter="\t", extrasaction="ignore"); w.writeheader()
    for r in viejas + filas: w.writerow(r)

# columna ultimo_medido en el registro PHVA (una por hipótesis)
por_id = {}
for r in filas:
    if r["id_phva"] == "": continue
    if r["nota"].startswith("SIN DATO FRESCO"): t = f"{r['regla']}: SIN DATO FRESCO (archivo {r['actualizado']})"
    elif not r["neto_usd"]: t = f"{r['regla']}: {r['nota']}"
    else: t = f"{r['regla']}: n {r['n']} neto {r['neto_usd']} sin top3 {r['sin_top3'] or 'n/d'} (resumen {r['actualizado']})"
    por_id.setdefault(str(r["id_phva"]), []).append(t)
cols = list(reg[0].keys())
if "ultimo_medido" not in cols: cols.append("ultimo_medido")
for r in reg:
    r["ultimo_medido"] = f"{HOY}: " + (" ; ".join(por_id[r["id"]]) if r["id"] in por_id else "sin resumen automático de esta hipótesis (no hay proceso que la mida hoy)")
with open("datos/phva_registro.tsv", "w", newline="") as fo:
    w = csv.DictWriter(fo, cols, delimiter="\t", lineterminator="\n"); w.writeheader()
    for r in reg: w.writerow(r)

print(f"PHVA DIARIO {AHORA:%Y-%m-%d %H:%M} UTC | reglas {len(filas)} | frescas {sum(1 for r in filas if r['neto_usd'])} | SIN DATO FRESCO {sum(1 for r in filas if r['nota'].startswith('SIN DATO FRESCO'))}")
for r in filas:
    print(f"  [{r['id_phva'] or '-'}] {r['regla']}: " + (f"n {r['n']} | ganancias {r['ganancias']} / pérdidas {r['perdidas']} | neto {r['neto_usd']} | sin top3 {r['sin_top3'] or 'n/d'} | {r['actualizado']} | {r['estado']}" if r["neto_usd"] else r["nota"] + f" | {r['actualizado']}"))
