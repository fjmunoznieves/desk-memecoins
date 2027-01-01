# Lista diaria de tokens HONESTOS que SÍ dieron utilidad en papel (pedido 111 de Fran, 23-dic; antes se hizo una sola vez).
# No inventa criterio nuevo: "honesto" = la etiqueta que ya pone cada proceso en papel:
#   - datos/wr_rh_sombra.tsv  : clase limpio_* y venta ok (sombra W-R RH limpia)
#   - datos/rh_copia_vivo.tsv : clase limpio_* (copia de compras Robinhood)
# BSC y Solana: hoy ningún proceso en papel pone etiqueta de limpio/no granja → se dice en el resumen, no se adivina.
# "Dio utilidad" = cerrada con usd20 > 0 (entrada 20 USD, costos ya descontados por cada proceso). Paper.
# Reconstruye datos/ganadores_limpios.tsv completo en cada corrida (lo llama scripts/control_rutina.sh una vez al día).
import csv, datetime as D, os
csv.field_size_limit(10**9)
COL = D.timezone(D.timedelta(hours=-5))

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def hora(ts):
    t = D.datetime.fromtimestamp(int(float(ts)), D.UTC)
    return t.strftime("%Y-%m-%d %H:%M"), t.astimezone(COL).strftime("%Y-%m-%d %I:%M %p")

filas, vistos = [], {}
def agrega(regla, cadena, ts, sym, tok, usd, motivo, etiqueta):
    u, c = hora(ts)
    filas.append(dict(regla=regla, cadena=cadena, hora_entrada_utc=u, hora_colombia=c, ticker=sym, contrato=tok, usd20=f"{usd:+.2f}",
                      motivo_salida=motivo, dexscreener=f"https://dexscreener.com/{cadena}/{tok}", etiqueta=etiqueta))

if os.path.exists("datos/wr_rh_sombra.tsv"):
    for r in csv.DictReader(open("datos/wr_rh_sombra.tsv", encoding="utf-8"), delimiter="\t"):
        vistos["W-R RH limpia"] = vistos.get("W-R RH limpia", 0) + 1
        u = num(r.get("usd20"))
        if r.get("estado") == "cerrada" and u is not None and u > 0 and (r.get("clase") or "").startswith("limpio") and r.get("venta") == "ok":
            agrega("W-R RH limpia (sombra)", "robinhood", r["t_entrada"], r["sym"], r["token"], u, r.get("motivo", ""), f"{r['clase']} + venta ok")
if os.path.exists("datos/rh_copia_vivo.tsv"):
    for r in csv.DictReader(open("datos/rh_copia_vivo.tsv", encoding="utf-8"), delimiter="\t"):
        vistos["Copia RH"] = vistos.get("Copia RH", 0) + 1
        u = num(r.get("usd20"))
        if r.get("estado") == "cerrada" and u is not None and u > 0 and (r.get("clase") or "").startswith("limpio"):
            agrega("Copia RH limpios", "robinhood", r["t_entrada"] or r["ts"], r["sym"], r["token"], u, r.get("motivo", ""), r["clase"])

filas.sort(key=lambda r: r["hora_entrada_utc"])
cols = ["regla", "cadena", "hora_entrada_utc", "hora_colombia", "ticker", "contrato", "usd20", "motivo_salida", "dexscreener", "etiqueta"]
with open("datos/ganadores_limpios.tsv", "w", newline="", encoding="utf-8") as fo:
    w = csv.DictWriter(fo, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(filas)
ahora = D.datetime.now(D.UTC)
por_dia = {}
for r in filas: por_dia[r["hora_colombia"][:10]] = por_dia.get(r["hora_colombia"][:10], 0) + 1
print(f"GANADORES LIMPIOS (paper) | {ahora:%Y-%m-%d %H:%M} UTC = {ahora.astimezone(COL):%Y-%m-%d %I:%M %p} Colombia")
print(f"  filas leídas: {vistos} | honestos con utilidad: {len(filas)} | suma usd20 +{sum(float(r['usd20']) for r in filas):.2f} (solo ganadoras, no es neto)")
print("  por día (Colombia): " + ", ".join(f"{d} {n}" for d, n in sorted(por_dia.items())[-10:]))
print("  BSC y Solana: sin etiqueta de limpio en los procesos en papel actuales (no se listan)")
