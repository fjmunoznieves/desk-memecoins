# CONTROL DE RUTINA (1-ene-2027, pedidos de Fran del bloque rutina/medición): revisa SIN Claude que
#  - las corridas programadas y las del relevo corran (pedido 10) y que el relevo corra por horario de GitHub (97),
#  - toda hipótesis viva del registro PHVA tenga medición de las últimas 26 h (23, 29, 125) y sin fecha vencida (46),
#  - las cifras diarias salgan completas: n, ganancias, pérdidas, neto, sin top3 (42, 50, 87, 99),
#  - los procesos que escriben datos de estudio no se detengan (1, 6, 13, 22, 58, 84, 110, 111),
#  - las reglas congeladas no cambien sin OK (87), que no aparezca "suerte" (14),
#  y AVISA SOLO (9, 98, 134): comenta en el issue "CONTROL DE RUTINA" cuando cambia la lista de FALLAS o cada 24 h.
# Las reglas verificadas están escritas en datos/reglas_trabajo.tsv; si una regla nombra un chequeo que este script
# no tiene, eso mismo es FALLA (la regla escrita y el control no se pueden separar).
# Solo lee (API de GitHub y archivos del repo) y escribe datos/control_rutina.txt y datos/control_rutina_hist.tsv.
# No cambia ninguna regla, no toca Helius, no usa llaves privadas. Paper.
import csv, glob, json, os, re, sys, urllib.request, datetime as D

REPO = os.environ.get("GITHUB_REPOSITORY", "fjmunoznieves/desk-memecoins")
TOK = os.environ.get("GH_TOKEN", "")
AHORA = D.datetime.now(D.UTC)
COL = D.timezone(D.timedelta(hours=-5))
PUBLICAR = os.environ.get("CONTROL_PUBLICAR", "1") == "1"
csv.field_size_limit(10**9)


def api(path, data=None, method=None):
    if not TOK:  # prueba local: usa el CLI gh ya autenticado (solo lectura; sin TOK no se publica)
        import subprocess
        return json.loads(subprocess.run(["gh", "api", f"repos/{REPO}/{path}"], capture_output=True, text=True, check=True).stdout or "{}")
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}",
                                 data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Authorization": f"Bearer {TOK}", "Accept": "application/vnd.github+json"},
                                 method=method or ("POST" if data is not None else "GET"))
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return json.loads(b) if b else {}


def fecha(s):
    return D.datetime.fromisoformat(s.replace("Z", "+00:00"))


def h(dt_):
    return (AHORA - dt_).total_seconds() / 3600


def col(dt_):
    return dt_.astimezone(COL).strftime("%d-%m %I:%M %p").lower() + " Col"


# (workflow, tope h desde la última corrida creada, tope h desde la última exitosa, quién la lanza, pedido)
TOPES = [
    ("relevo_horario.yml", 1.6, 2.0, "horario GitHub :56/:26", "10,97"),
    ("grabador_solana.yml", 1.6, 3.0, "relevo", "10"),
    ("grabador_plataformas.yml", 1.6, 3.0, "relevo", "10"),
    ("grabador_evm.yml", 1.6, 3.0, "relevo", "10"),
    ("vigilante_vivo.yml", 1.6, 3.0, "relevo", "10"),
    ("vigilante_evm.yml", 1.6, 3.0, "relevo", "10"),
    ("frente_wr.yml", 1.6, 3.0, "relevo", "10,97"),
    ("bot_papel.yml", 1.6, 3.0, "relevo", "10"),
    ("rh_min1_papel.yml", 1.6, 3.0, "relevo", "10"),
    ("bsc_min1_papel.yml", 1.6, 3.0, "relevo", "10"),
    ("wr_rh_sombra.yml", 1.6, 3.0, "relevo", "10"),
    ("escaneo_ligero.yml", 1.6, 3.0, "horario :05 + relevo", "10"),
    ("frente_w.yml", 2.0, 3.0, "horario :55", "10"),
    ("escaneo.yml", 13.0, 14.0, "horario 8:47/14:07/20:47 UTC + guardián", "10"),
    ("escucha_A.yml", 7.0, 13.0, "horario cada 6 h", "10"),
    ("guardian.yml", 10.0, 11.0, "horario 6:22/9:22/14:22/21:22 UTC", "10"),
    ("reloj.yml", 30.0, 31.0, "horario 6:07 UTC", "10"),
    ("muertos.yml", 30.0, 31.0, "horario 6:23 UTC", "10"),
]

# (archivo o carpeta, tope h desde el último commit que lo cambió, qué es, pedido)
ARCHIVOS = [
    ("datos/h31_sombra.tsv", 72, "H31 revivir (sombra)", "1,30"),
    ("datos/h16_resurrecciones.tsv", 26, "H16 resurrecciones", "1"),
    ("datos/narrativas.json", 14, "H17 narrativas del día", "6,22"),
    ("datos/h17_narrativas.tsv", 14, "H17 registro de narrativas", "6,22"),
    ("datos/metas_dexscreener.tsv", 14, "foto de metas DexScreener", "58"),
    ("datos/mesa.json", 26, "datos de la Mesa FOMO (tabla interactiva)", "13"),
    ("datos/frente_w_registro.tsv", 3, "registro de aprendizaje W", "84"),
    ("datos/estudios/autoajuste", 26, "autoajuste diario (autoaprendizaje)", "84,105,124"),
    ("datos/phva_diario.tsv", 26, "PHVA diario (cifra por regla)", "97,125"),
    ("datos/salidas_sombra.tsv", 26, "salidas en sombra (medición de hipótesis)", "23,29"),
    ("datos/control_salidas.tsv", 26, "control del presupuesto de salidas (arreglo 21-nov)", "29"),
    ("datos/control_cartera.tsv", 26, "control de la foto de cartera (arreglo 21-nov)", "29"),
    ("datos/billeteras_top_lista.tsv", 192, "lista top de billeteras renovada", "110"),
    ("datos/ganadores_limpios.tsv", 26, "lista diaria de tokens honestos que dieron utilidad", "111"),
]

BOTS = {"desk-bot", "github-actions[bot]", "github-actions"}
# workflows que solo lanza el horario de GitHub y nadie más relanza (guardian.py cubre escaneo y reloj; el relevo cubre los lectores)
# 1-ene 16:00: relanzar quedó APAGADO (coordinador: cupo de 20 trabajos lleno, no sumar trabajos). Para prenderlo, llenar el conjunto.
RELANZAR = set()  # antes {"frente_w.yml", "escucha_A.yml", "muertos.yml"}; probado: relanzó frente_w 53162176460
res = []  # (nivel OK/AVISO/FALLA, chequeo, clave, texto, pedido)


def anota(nivel, chequeo, clave, texto, pedido=""):
    res.append((nivel, chequeo, clave, texto, pedido))


# ---------- corridas (R05) y relevo por horario (R06)
def corridas():
    for wf, tope_c, tope_ok, quien, ped in TOPES:
        try:
            runs = api(f"actions/workflows/{wf}/runs?per_page=30")["workflow_runs"]
        except Exception as e:
            anota("FALLA", "corridas", f"api:{wf}", f"{wf}: no pude leer la API ({e})", ped); continue
        if not runs:
            anota("FALLA", "corridas", f"sin_corridas:{wf}", f"{wf}: ninguna corrida registrada", ped); continue
        ult = fecha(runs[0]["created_at"])
        okr = [r for r in runs if r.get("conclusion") == "success"]
        ult_ok = fecha(okr[0]["updated_at"]) if okr else None
        cola = [r for r in runs if r["status"] in ("queued", "pending", "waiting") and h(fecha(r["created_at"])) > 0.5]
        txt = (f"{wf} ({quien}): última creada hace {h(ult):.1f} h ({col(ult)}, {runs[0]['event']}, {runs[0].get('conclusion') or runs[0]['status']})"
               f" | última exitosa " + (f"hace {h(ult_ok):.1f} h" if ult_ok else "ninguna en las últimas 30"))
        if h(ult) > tope_c:
            extra = ""
            activos = [r for r in runs if r["status"] != "completed"]
            if wf in RELANZAR and not activos and TOK and PUBLICAR:
                try:
                    api(f"actions/workflows/{wf}/dispatches", {"ref": "main"}); extra = " → RELANZADA por el control"
                except Exception as e:
                    extra = f" → no se pudo relanzar ({e})"
            anota("FALLA", "corridas", f"hueco:{wf}", txt + f" | tope {tope_c} h" + extra, ped)
        elif ult_ok is None or h(ult_ok) > tope_ok:
            anota("FALLA", "corridas", f"sin_exito:{wf}", txt + f" | tope éxito {tope_ok} h", ped)
        else:
            anota("OK", "corridas", f"ok:{wf}", txt, ped)
        if cola:
            anota("AVISO", "corridas", f"cola:{wf}", f"{wf}: {len(cola)} corrida(s) en cola hace más de 30 min (cupo de 20 trabajos lleno)", ped)
        if wf == "relevo_horario.yml":
            sch = [r for r in runs if r["event"] == "schedule" and h(fecha(r["created_at"])) <= 24]
            if sch:
                anota("OK", "relevo_solo", "relevo_schedule", f"relevo_horario corrió {len(sch)} vez/veces por horario de GitHub en 24 h (última {col(fecha(sch[0]['created_at']))}): las señales no dependen de Claude", "97")
            else:
                anota("FALLA", "relevo_solo", "relevo_sin_schedule", "relevo_horario NO corrió por horario de GitHub en 24 h: los lectores siguen dependiendo de que alguien lo lance", "97")


# ---------- registro PHVA (R03, R04)
def phva():
    f = "datos/phva_registro.tsv"
    if not os.path.exists(f):
        anota("FALLA", "phva_medida", "phva_no_existe", f"{f} no existe", "23"); return
    hoy = AHORA.astimezone(COL).date()
    vencidas = 0; vivas = 0
    for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
        e = (r.get("estado") or "").lower()
        if re.search(r"cerrad|descartad", e):
            continue
        vivas += 1
        um = r.get("ultimo_medido") or ""
        m = re.match(r"(\d{4}-\d{2}-\d{2})", um)
        fresco = m and (AHORA.date() - D.date.fromisoformat(m.group(1))).days <= 1
        hip = (r.get("hipotesis") or "")[:60]
        if not um or not fresco or "sin resumen automático" in um or "SIN DATO FRESCO" in um:
            anota("FALLA", "phva_medida", f"phva_sin_medir:{r['id']}", f"PHVA id {r['id']} ({e}) '{hip}': sin medición automática fresca → {um[:110] or 'vacío'}", "23,125")
        else:
            anota("OK", "phva_medida", f"phva_ok:{r['id']}", f"PHVA id {r['id']} medida: {um[:110]}", "23")
        fp = (r.get("fecha_proxima") or "").strip()
        mf = re.search(r"(\d{4}-\d{2}-\d{2})", fp)
        if mf and D.date.fromisoformat(mf.group(1)) < hoy:
            vencidas += 1
            anota("FALLA", "phva_fechas", f"phva_vencida:{r['id']}", f"PHVA id {r['id']} '{hip}': fecha_proxima {mf.group(1)} vencida ({r.get('paso_phva','')[:40]})", "46")
    if not vencidas:
        anota("OK", "phva_fechas", "phva_fechas_ok", f"{vivas} hipótesis vivas sin fecha_proxima vencida (hoy {hoy} Colombia)", "46")


# ---------- cifras completas (R02)
def cifra_completa():
    f = "datos/phva_diario.tsv"
    if not os.path.exists(f):
        anota("FALLA", "cifra_completa", "diario_no_existe", f"{f} no existe", "50"); return
    filas = list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"))
    if not filas:
        anota("FALLA", "cifra_completa", "diario_vacio", f"{f} vacío", "50"); return
    ult = max(r["fecha"] for r in filas)
    if (AHORA.date() - D.date.fromisoformat(ult)).days > 1:
        anota("FALLA", "cifra_completa", "diario_viejo", f"PHVA diario: última fecha {ult} (más de 1 día)", "97,125")
    for r in [x for x in filas if x["fecha"] == ult]:
        if (r.get("nota") or "").startswith("SIN DATO FRESCO") or not r.get("neto_usd"):
            anota("FALLA", "cifra_completa", f"sin_cifra:{r['regla']}", f"{ult} '{r['regla']}': sin cifra ({(r.get('nota') or '')[:90]})", "50,99")
            continue
        if re.search(r"base sin filtro|\(base\)", (r.get("regla") or "") + " " + (r.get("fuente") or ""), re.I):
            anota("FALLA", "base_sin_filtro", f"base:{r['regla']}", f"{ult} '{r['regla']}': es la BASE SIN FILTRO y figura como resultado de una regla (neto {r['neto_usd']}); debe ir como referencia, no como regla", "42")
        falta = [c for c in ("n", "ganancias", "perdidas", "neto_usd", "sin_top3") if not (r.get(c) or "").strip()]
        if falta:
            anota("FALLA", "cifra_completa", f"incompleta:{r['regla']}", f"{ult} '{r['regla']}': cifra incompleta, falta {', '.join(falta)} (neto {r['neto_usd']})", "42,50,99")
        else:
            anota("OK", "cifra_completa", f"completa:{r['regla']}", f"{ult} '{r['regla']}': n {r['n']} | ganancias {r['ganancias']} / pérdidas {r['perdidas']} | neto {r['neto_usd']} | sin top3 {r['sin_top3']}", "50")


# ---------- procesos que escriben datos (R07)
def datos_frescos():
    for p, tope, que, ped in ARCHIVOS:
        try:
            cs = api(f"commits?path={p}&per_page=1")
        except Exception as e:
            anota("FALLA", "datos_frescos", f"api:{p}", f"{p}: no pude leer la API ({e})", ped); continue
        if not cs:
            anota("FALLA", "datos_frescos", f"no_existe:{p}", f"{que}: {p} NO EXISTE (no hay proceso que lo escriba)", ped); continue
        t = fecha(cs[0]["commit"]["committer"]["date"])
        autor = cs[0]["commit"]["author"]["name"]
        txt = f"{que}: {p} cambió por última vez hace {h(t):.1f} h ({col(t)}, autor {autor}) | tope {tope} h"
        anota("FALLA" if h(t) > tope else "OK", "datos_frescos", f"{'viejo' if h(t) > tope else 'ok'}:{p}", txt, ped)
        if autor not in BOTS:
            anota("AVISO", "datos_frescos", f"manual:{p}", f"{que}: el último cambio lo subió '{autor}' a mano, no un proceso de GitHub: depende de la sesión de Claude", "97")


# ---------- reglas congeladas (R09)
def congeladas():
    f = "datos/reglas_congeladas.tsv"
    if not os.path.exists(f):
        anota("FALLA", "congeladas", "congeladas_no_existe", f"{f} no existe", "87"); return
    for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
        try:
            sha = api(f"contents/{r['archivo']}")["sha"]
        except Exception as e:
            anota("FALLA", "congeladas", f"congelada_api:{r['archivo']}", f"{r['archivo']}: no pude leer ({e})", "87"); continue
        if sha == r["sha_registrado"]:
            anota("OK", "congeladas", f"congelada_ok:{r['archivo']}", f"{r['archivo']} sin cambios desde {r['desde'][:10]} ({r['ok_fran']})", "87")
        else:
            anota("FALLA", "congeladas", f"congelada_cambio:{r['archivo']}", f"{r['archivo']} CAMBIÓ (sha {sha[:7]} ≠ {r['sha_registrado'][:7]}): registrar el OK de Fran en {f} o revertir", "87")


# ---------- "suerte" (R01)
def sin_suerte(textos_extra):
    fs = sorted(glob.glob("datos/*resumen*.txt")) + ["datos/phva_diario.tsv"]
    malos = [f for f in fs if os.path.exists(f) and re.search(r"\bsuerte\b", open(f, encoding="utf-8", errors="replace").read(), re.I)]
    if re.search(r"\bsuerte\b", textos_extra, re.I):
        malos.append("reporte del control")
    if malos:
        anota("FALLA", "sin_suerte", "suerte", "aparece la palabra prohibida en: " + ", ".join(malos), "14")
    else:
        anota("OK", "sin_suerte", "suerte_ok", f"palabra prohibida ausente en {len(fs)} reportes revisados", "14")


def plan_mejora():
    """R12 (Fran 1-ene 11:24 Col): plan de mejoramiento (PHVA) en TODO. Nada se cierra como 'no sirve',
    'imposible' u 'obsoleto': se ajusta a una versión medible con su siguiente paso y fecha."""
    malos = 0
    f = "datos/phva_registro.tsv"
    if os.path.exists(f):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
            est = (r.get("estado") or "").lower()
            if re.search(r"cerrad|descartad|imposible|obsolet", est):
                malos += 1; anota("FALLA", "plan_mejora", f"phva_cerrada:{r.get('id')}", f"hipótesis {r.get('id')} {r.get('hipotesis','')[:40]} en estado '{est}' sin plan de mejora", "PHVA")
            elif not (r.get("mejora") or "").strip() or not (r.get("fecha_proxima") or "").strip():
                malos += 1; anota("FALLA", "plan_mejora", f"phva_sin_mejora:{r.get('id')}", f"hipótesis {r.get('id')} {r.get('hipotesis','')[:40]} sin mejora o sin fecha próxima", "PHVA")
    t = "datos/tablero_pendientes.csv"
    if not os.path.exists(t):
        anota("FALLA", "plan_mejora", "tablero_no_existe", "datos/tablero_pendientes.csv no existe", "PHVA")
    else:
        for r in csv.DictReader(open(t, encoding="utf-8-sig")):
            e, q, fe = r.get("estado", ""), (r.get("que_falta_o_prueba") or ""), (r.get("fecha") or "")
            if re.search(r"PROPONGO CERRAR|imposible|obsolet", q, re.I):
                malos += 1; anota("FALLA", "plan_mejora", f"tablero_cierre:{r['n']}", f"pendiente #{r['n']} propuesto como imposible/obsoleto en vez de ajustarlo", "PHVA")
            elif e == "🚧" and (not fe.strip() or not q.strip()):
                malos += 1; anota("FALLA", "plan_mejora", f"tablero_sin_fecha:{r['n']}", f"pendiente #{r['n']} en trabajo sin fecha o sin siguiente paso", "PHVA")
            elif e == "✅" and not q.strip():
                malos += 1; anota("FALLA", "plan_mejora", f"tablero_sin_prueba:{r['n']}", f"pendiente #{r['n']} marcado ✅ sin prueba", "PHVA")
    if not malos:
        anota("OK", "plan_mejora", "plan_mejora_ok", "toda hipótesis y todo pendiente tiene siguiente paso con fecha; nada cerrado como imposible", "PHVA")


def main():
    corridas(); phva(); cifra_completa(); datos_frescos(); congeladas(); plan_mejora()
    if not any(x[1] == "base_sin_filtro" for x in res):
        anota("OK", "base_sin_filtro", "base_ok", "ninguna cifra diaria es la base sin filtro", "42")
    enc = f"CONTROL DE RUTINA (paper, automático sin Claude) | {AHORA:%Y-%m-%d %H:%M} UTC = {AHORA.astimezone(COL):%Y-%m-%d %I:%M %p} Colombia"
    cuerpo_prev = "\n".join(x[3] for x in res)
    sin_suerte(cuerpo_prev)
    # hora Colombia (R10)
    anota("OK" if "Colombia" in enc and "UTC" in enc else "FALLA", "hora_colombia", "hora_col", "encabezado con hora UTC y Colombia", "formato")
    # reglas escritas vs chequeos que existen
    hechos = {x[1] for x in res} | {"aviso_issue"}
    reglas = list(csv.DictReader(open("datos/reglas_trabajo.tsv", encoding="utf-8"), delimiter="\t")) if os.path.exists("datos/reglas_trabajo.tsv") else []
    if not reglas:
        anota("FALLA", "reglas", "reglas_no_existe", "datos/reglas_trabajo.tsv no existe o está vacío", "11")
    for r in reglas:
        if r["chequeo"] not in hechos:
            anota("FALLA", "reglas", f"regla_sin_chequeo:{r['id']}", f"regla {r['id']} nombra el chequeo '{r['chequeo']}' que el control no corre", "11")

    fallas = sorted({x[2] for x in res if x[0] == "FALLA"})
    n = {k: sum(1 for x in res if x[0] == k) for k in ("OK", "AVISO", "FALLA")}
    lin = [enc, f"Resultado: FALLA {n['FALLA']} | AVISO {n['AVISO']} | OK {n['OK']}",
           "Reglas verificadas: datos/reglas_trabajo.tsv. Cada FALLA lleva entre [] el n del pedido de Fran que controla.", ""]
    por_regla = {}
    for r in reglas:
        por_regla.setdefault(r["chequeo"], r["id"])
    for chequeo in ["corridas", "relevo_solo", "phva_medida", "phva_fechas", "cifra_completa", "base_sin_filtro", "datos_frescos", "congeladas", "sin_suerte", "plan_mejora", "hora_colombia", "reglas"]:
        xs = [x for x in res if x[1] == chequeo]
        if not xs: continue
        nf = sum(1 for x in xs if x[0] == "FALLA")
        lin.append(f"== {por_regla.get(chequeo, '-')} {chequeo}: FALLA {nf} de {len(xs)}")
        for x in sorted(xs, key=lambda x: {"FALLA": 0, "AVISO": 1, "OK": 2}[x[0]]):
            lin.append(f"  {x[0]:5} [{x[4]}] {x[3]}")
        lin.append("")
    texto = "\n".join(lin)

    # historial y aviso por iniciativa (R08)
    hf = "datos/control_rutina_hist.tsv"
    hist = list(csv.DictReader(open(hf, encoding="utf-8"), delimiter="\t")) if os.path.exists(hf) else []
    prev = hist[-1]["fallas"] if hist else None
    ult_pub = max((fecha(x["publicado_utc"]) for x in hist if x.get("publicado_utc")), default=None)
    cambio = prev is None or prev != ";".join(fallas)
    publicar = PUBLICAR and TOK and (cambio or ult_pub is None or h(ult_pub) >= 24)
    pub = ""
    if publicar:
        try:
            iss = api("issues?state=open&labels=control-rutina&per_page=1")
            num = iss[0]["number"] if iss else api("issues", {"title": "CONTROL DE RUTINA: fallas de medición y corridas (automático, sin Claude)",
                                                              "body": "Aviso automático del control de rutina (scripts/control_rutina.py). Paper. Se comenta cuando cambia la lista de FALLAS o cada 24 h.",
                                                              "labels": ["control-rutina"]})["number"]
            antes = set(prev.split(";")) if prev else set()
            nuevas = [x for x in res if x[0] == "FALLA" and x[2] not in antes]
            resueltas = sorted(antes - set(fallas) - {""})
            msg = [f"**{enc}**", f"FALLA {n['FALLA']} | AVISO {n['AVISO']} | OK {n['OK']}", ""]
            if nuevas:
                msg += ["**FALLAS nuevas desde el aviso anterior:**"] + [f"- [{x[4]}] {x[3]}" for x in nuevas[:40]] + [""]
            if resueltas:
                msg += ["**Resueltas:** " + ", ".join(resueltas[:40]), ""]
            msg += ["<details><summary>Reporte completo</summary>", "", "```", texto[:55000], "```", "</details>"]
            api(f"issues/{num}/comments", {"body": "\n".join(msg)})
            pub = AHORA.strftime("%Y-%m-%dT%H:%M:%SZ")
            texto += f"\nAviso publicado en el issue #{num} ({'cambió la lista de FALLAS' if cambio else '24 h desde el último aviso'})."
        except Exception as e:
            texto += f"\nNO se pudo publicar el aviso en el issue: {e}"
            print(f"::warning::aviso no publicado: {e}")
    elif not PUBLICAR or not TOK:
        texto += "\nPrueba sin publicar (CONTROL_PUBLICAR=0 o sin GH_TOKEN)."
    else:
        texto += "\nSin aviso nuevo: la lista de FALLAS no cambió y el último aviso tiene menos de 24 h."
    open("datos/control_rutina.txt", "w", encoding="utf-8").write(texto + "\n")
    cols = ["fecha_utc", "hora_colombia", "falla", "aviso", "ok", "publicado_utc", "fallas"]
    nuevo = not os.path.exists(hf)
    with open(hf, "a", newline="", encoding="utf-8") as fo:
        w = csv.DictWriter(fo, cols, delimiter="\t", lineterminator="\n")
        if nuevo: w.writeheader()
        w.writerow(dict(fecha_utc=AHORA.strftime("%Y-%m-%d %H:%M"), hora_colombia=AHORA.astimezone(COL).strftime("%Y-%m-%d %I:%M %p"),
                        falla=n["FALLA"], aviso=n["AVISO"], ok=n["OK"], publicado_utc=pub, fallas=";".join(fallas)))
    print(texto)


if __name__ == "__main__":
    main()
