#!/usr/bin/env python3
"""BOT W-R (MODO PAPEL). Sigue las señales del frente W-R (repo desk-memecoins, datos/frente_wr.tsv) y simula compra y venta
con las mismas salidas del estudio: BSC = W-3 (mitad en x2 + trailing 30 % desde el máximo, piso -35 %), Robinhood = W-4
(TP x2 / piso -50 %), cierre a las 24 h. No tiene llave ni firma nada: este archivo NO puede mover dinero.
Solo librería estándar de Python 3.10+. Configuración: config.ini (copiar de config.ini.ejemplo)."""
import configparser, csv, io, json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

DIR = os.path.dirname(os.path.abspath(__file__))
CFG = configparser.ConfigParser(); CFG.read(os.path.join(DIR, "config.ini"))
def c(k, d=None, t=str):
    v = CFG.get("bot", k, fallback=None)
    return d if v in (None, "") else t(v)
MODO = c("modo", "papel")
if MODO != "papel": sys.exit("Este bot solo funciona en modo papel (no tiene función de compra real).")
REPO = c("repo", "fjmunoznieves/desk-memecoins")
REGLAS = {r.strip() for r in c("reglas", "bsc,robinhood").split(",") if r.strip()}
MONTO = c("monto_usd", 20, float); MAX_ABIERTAS = c("max_abiertas", 5, int)
TOPE_DIA = c("tope_perdida_diaria_usd", 60, float); PAUSA_N = c("pausa_tras_perdidas_seguidas", 4, int)
PAUSA_H = c("horas_de_pausa", 12, float); IMP_MAX = c("impuesto_max", 0.10, float); IMPACTO_MAX = c("impacto_max", 0.03, float)
CAPITAL = {k: c(f"capital_{k}", 0, float) for k in ("bsc", "robinhood")}  # 0 = sin caja (solo tope de abiertas)
ATRASO_MAX = c("atraso_max_min", 15, float); FEE = 0.0025; GAS = c("gas_usd", 0.10, float)
TG_TOKEN = c("telegram_token", ""); TG_CHAT = c("telegram_chat_id", ""); GH_TOKEN = c("github_token", "") or os.environ.get("GH_TOKEN_BOT", "")
SEG_PRECIO = c("segundos_precio", 15, int); SEG_SENAL = c("segundos_senal", 30 if GH_TOKEN else 75, int)
SDIR = os.environ.get("BOT_DIR") or DIR; os.makedirs(SDIR, exist_ok=True)  # BOT_DIR: carpeta de estado (GitHub Actions)
EST = os.path.join(SDIR, "estado.json"); OPS = os.path.join(SDIR, "operaciones.tsv"); LOG = os.path.join(SDIR, "bot.log")
FIN = time.time() + 60 * float(os.environ.get("BOT_MINUTOS") or 0) if os.environ.get("BOT_MINUTOS") else None  # turnos en Actions
DS_CHAIN = {"bsc": "bsc", "robinhood": "robinhood"}

def ahora(): return time.time()
def hora(t=None): return datetime.fromtimestamp(t or ahora(), timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
def log(m):
    line = f"{hora()} {m}"; print(line, flush=True)
    with open(LOG, "a") as h: h.write(line + "\n")
def http(url, headers=None, data=None, timeout=15):
    h = {"User-Agent": "bot-wr-papel/1.0", "Accept": "application/json"}; h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout).read()
def tg(msg):
    if not (TG_TOKEN and TG_CHAT): return
    try: http(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data=urllib.parse.urlencode({"chat_id": TG_CHAT, "text": msg[:4000]}).encode())
    except Exception as e: log(f"telegram falló: {e}")
def avisar(m): log(m); tg(m)

def cargar():
    if os.path.exists(EST): return json.load(open(EST))
    return {"inicio": ahora(), "vistos": [], "abiertas": {}, "pausado_hasta": 0, "pausa_manual": False, "perdidas_seguidas": 0,
            "dia": "", "pnl_dia": 0.0, "tg_offset": 0, "ultimo_sha": ""}
def caja(E):
    E.setdefault("caja", {})
    for k, v in CAPITAL.items():
        if v > 0: E["caja"].setdefault(k, v)
    return E["caja"]
def guardar(E):
    tmp = EST + ".tmp"; json.dump(E, open(tmp, "w"), indent=1); os.replace(tmp, EST)
def registrar(fila):
    nuevo = not os.path.exists(OPS)
    with open(OPS, "a", newline="") as h:
        w = csv.writer(h, delimiter="\t")
        if nuevo: w.writerow(["hora_utc", "evento", "cadena", "token", "sym", "precio", "usd", "pnl_usd", "detalle"])
        w.writerow(fila)

# ---------- señales ----------
def senales(E):
    gh = {"Authorization": f"Bearer {GH_TOKEN}"} if GH_TOKEN else {}
    sha = json.loads(http(f"https://api.github.com/repos/{REPO}/commits/main", gh))["sha"]
    if sha == E["ultimo_sha"]: return []
    raw = http(f"https://raw.githubusercontent.com/{REPO}/{sha}/datos/frente_wr.tsv").decode()
    E["ultimo_sha"] = sha
    return list(csv.DictReader(io.StringIO(raw), delimiter="\t"))

# ---------- mercado ----------
def pares(cadena, pools):
    out = {}
    for i in range(0, len(pools), 25):
        d = json.loads(http(f"https://api.dexscreener.com/latest/dex/pairs/{DS_CHAIN[cadena]}/{','.join(pools[i:i + 25])}"))
        for p in d.get("pairs") or []: out[p["pairAddress"].lower()] = p
    return out
def impuestos(cadena, token):
    if cadena != "bsc": return None, None, None  # GoPlus no cubre Robinhood
    d = json.loads(http(f"https://api.gopluslabs.io/api/v1/token_security/56?contract_addresses={token}"))
    r = (d.get("result") or {}).get(token.lower()) or {}
    f = lambda k: float(r[k]) if r.get(k) not in (None, "") else None
    return f("buy_tax"), f("sell_tax"), r.get("is_honeypot") == "1"

# ---------- reglas de riesgo ----------
def puede_entrar(E, cad=None):
    t = ahora()
    if E["pausa_manual"]: return "pausado a mano (/reanudar)"
    if t < E["pausado_hasta"]: return f"pausa hasta {hora(E['pausado_hasta'])}"
    if len(E["abiertas"]) >= MAX_ABIERTAS: return f"máximo {MAX_ABIERTAS} posiciones abiertas"
    if cad and CAPITAL.get(cad, 0) > 0 and caja(E)[cad] < MONTO - 1e-9:
        return f"caja {cad} insuficiente ({caja(E)[cad]:.2f} USD; cupos = caja / {MONTO:.0f})"
    if TOPE_DIA > 0 and E["pnl_dia"] <= -TOPE_DIA: return f"tope de pérdida diaria ({E['pnl_dia']:+.2f} USD)"
    return None

def entrar(E, s, par):
    cad, tok = s["cadena"], s["token"]
    precio = float(par.get("priceUsd") or 0); liq = float((par.get("liquidity") or {}).get("usd") or 0)
    if precio <= 0 or liq <= 0: return f"sin precio/liquidez en DexScreener"
    impacto = MONTO / (liq / 2 + MONTO)
    if impacto > IMPACTO_MAX: return f"impacto {impacto:.1%} > {IMPACTO_MAX:.0%}"
    bt, st, hp = impuestos(cad, tok)
    if hp: return "honeypot según GoPlus"
    if (bt or 0) > IMP_MAX or (st or 0) > IMP_MAX: return f"impuesto compra {bt} / venta {st} > {IMP_MAX}"
    if CAPITAL.get(cad, 0) > 0: caja(E)[cad] -= MONTO  # el gas de compra sale de la reserva de gas (BNB), no de la caja
    tokens = MONTO * (1 - FEE) * (1 - (bt or 0)) * (1 - impacto) / precio
    E["abiertas"][tok] = {"cadena": cad, "sym": s["sym"], "pool": s["pool"], "ts_senal": float(s["ts"]), "t_entrada": ahora(), "p_entrada": precio,
                          "tokens": tokens, "cobrado": 0.0, "max": precio, "armado": False, "sell_tax": st or 0.0,
                          "sin_precio_desde": 0}
    registrar([hora(), "COMPRA (papel)", cad, tok, s["sym"], f"{precio:.10g}", f"{MONTO:.2f}", "", f"impacto {impacto:.2%} imp {bt}/{st} liq {liq:.0f}"])
    avisar(f"🟢 COMPRA (papel) {s['sym']} {cad}\n{tok}\nprecio {precio:.6g} | {MONTO:.0f} USD | impacto {impacto:.2%} | impuestos {bt}/{st}\n"
           f"https://dexscreener.com/{DS_CHAIN[cad]}/{s['pool']}")
    return None

def vender(E, tok, frac, precio, motivo, par):
    p = E["abiertas"][tok]; liq = float(((par or {}).get("liquidity") or {}).get("usd") or 0)
    impacto = 1.0 if liq <= 0 else (p["tokens"] * frac * precio) / (liq / 2 + p["tokens"] * frac * precio)
    usd = p["tokens"] * frac * precio * (1 - FEE) * (1 - p["sell_tax"]) * (1 - impacto) - GAS
    p["cobrado"] += usd
    if CAPITAL.get(p["cadena"], 0) > 0: caja(E)[p["cadena"]] += usd
    p["tokens"] -= p["tokens"] * frac
    registrar([hora(), f"VENTA (papel) {motivo}", p["cadena"], tok, p["sym"], f"{precio:.10g}", f"{usd:.2f}", "", f"fracción {frac:.2f} impacto {impacto:.2%}"])
    return usd

def cerrar(E, tok, motivo):
    p = E["abiertas"].pop(tok); pnl = p["cobrado"] - MONTO - GAS
    E["pnl_dia"] += pnl
    E["perdidas_seguidas"] = E["perdidas_seguidas"] + 1 if pnl < 0 else 0
    registrar([hora(), "CIERRE (papel)", p["cadena"], tok, p["sym"], "", f"{p['cobrado']:.2f}", f"{pnl:+.2f}", motivo])
    cj = f" | caja {p['cadena']} {caja(E)[p['cadena']]:.2f}" if CAPITAL.get(p["cadena"], 0) > 0 else ""
    avisar(f"{'✅' if pnl >= 0 else '🔴'} CIERRE (papel) {p['sym']} {p['cadena']} | {motivo} | {pnl:+.2f} USD | día {E['pnl_dia']:+.2f}{cj}")
    if PAUSA_N > 0 and E["perdidas_seguidas"] >= PAUSA_N:
        E["pausado_hasta"] = ahora() + PAUSA_H * 3600; E["perdidas_seguidas"] = 0
        avisar(f"⏸ {PAUSA_N} pérdidas seguidas: pausa de entradas hasta {hora(E['pausado_hasta'])}")

def vigilar(E):
    for cad in {p["cadena"] for p in E["abiertas"].values()}:
        toks = [t for t, p in E["abiertas"].items() if p["cadena"] == cad]
        try: P = pares(cad, [E["abiertas"][t]["pool"] for t in toks])
        except Exception as e: log(f"DexScreener falló ({cad}): {e}"); continue
        for tok in toks:
            p = E["abiertas"][tok]; par = P.get(p["pool"].lower()); x = float((par or {}).get("priceUsd") or 0)
            if x <= 0:
                p["sin_precio_desde"] = p["sin_precio_desde"] or ahora()
                if ahora() - p["sin_precio_desde"] > 1800: cerrar(E, tok, "sin precio 30 min (rug): pérdida total")
                continue
            p["sin_precio_desde"] = 0; p["max"] = max(p["max"], x); r = x / p["p_entrada"]; vence = ahora() - p["t_entrada"] > 86400
            if cad == "bsc":  # W-3
                if not p["armado"] and r < 0.65: vender(E, tok, 1.0, x, "piso -35 %", par); cerrar(E, tok, "piso -35 %")
                elif not p["armado"] and r >= 2: vender(E, tok, 0.5, x, "mitad en x2", par); p["armado"] = True; avisar(f"💰 mitad vendida en x2 {p['sym']} (papel)")
                elif p["armado"] and x < p["max"] * 0.70:
                    vender(E, tok, 1.0, x, "trailing 30 %", par); cerrar(E, tok, f"mitad x2 + trailing 30 % (máx x{p['max'] / p['p_entrada']:.2f})")
                elif vence: vender(E, tok, 1.0, x, "fin 24 h", par); cerrar(E, tok, "fin 24 h")
            else:  # W-4 Robinhood
                if r >= 2: vender(E, tok, 1.0, x, "TP x2", par); cerrar(E, tok, "TP x2")
                elif r < 0.5: vender(E, tok, 1.0, x, "piso -50 %", par); cerrar(E, tok, "piso -50 %")
                elif vence: vender(E, tok, 1.0, x, "fin 24 h", par); cerrar(E, tok, "fin 24 h")

def revisar_senales(E):
    try: S = senales(E)
    except Exception as e: log(f"no se pudieron leer señales: {e}"); return
    if not S: return
    vistos = set(E["vistos"]); nuevas = []
    for s in S:
        k = s["token"].lower()
        if k in vistos: continue
        vistos.add(k); E["vistos"].append(k)
        if s.get("cadena") not in REGLAS or s.get("estado") not in ("pendiente", "") or not s.get("pool"): continue
        atraso = (ahora() - float(s["ts"])) / 60
        if float(s["ts"]) < E["inicio"] or atraso > ATRASO_MAX: continue
        nuevas.append((s, atraso))
    for s, atraso in nuevas:
        motivo = puede_entrar(E, s["cadena"])
        if not motivo:
            try: motivo = entrar(E, s, pares(s["cadena"], [s["pool"]]).get(s["pool"].lower()) or {})
            except Exception as e: motivo = f"error al consultar: {e}"
        if motivo:
            registrar([hora(), "SALTADA", s["cadena"], s["token"], s["sym"], "", "", "", motivo])
            avisar(f"⚪ señal {s['sym']} {s['cadena']} saltada: {motivo} (atraso {atraso:.1f} min)")

def telegram_comandos(E):
    if not (TG_TOKEN and TG_CHAT): return
    try: d = json.loads(http(f"https://api.telegram.org/bot{TG_TOKEN}/getUpdates?offset={E['tg_offset']}&timeout=0"))
    except Exception: return
    for u in d.get("result", []):
        E["tg_offset"] = u["update_id"] + 1; m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) != str(TG_CHAT): continue
        t = (m.get("text") or "").strip().lower()
        if t.startswith("/pausar"): E["pausa_manual"] = True; tg("⏸ entradas pausadas (las abiertas se siguen vigilando)")
        elif t.startswith("/reanudar"): E["pausa_manual"] = False; E["pausado_hasta"] = 0; tg("▶️ entradas reanudadas")
        elif t.startswith("/estado"):
            ab = "\n".join(f"- {p['sym']} {p['cadena']} desde {hora(p['t_entrada'])[11:16]} {'(mitad cobrada)' if p['armado'] else ''}" for p in E["abiertas"].values())
            tg(f"Modo {MODO} | abiertas {len(E['abiertas'])}/{MAX_ABIERTAS}\n{ab or '-'}\nresultado del día {E['pnl_dia']:+.2f} USD | "
               f"{'PAUSADO' if E['pausa_manual'] or ahora() < E['pausado_hasta'] else 'activo'}")

def main():
    E = cargar(); avisar(f"🤖 bot W-R iniciado en modo {MODO} | reglas {','.join(sorted(REGLAS))} | {MONTO:.0f} USD por entrada | "
                         f"cajas {caja(E)} | máx {MAX_ABIERTAS} abiertas | tope día -{TOPE_DIA:.0f} USD | abiertas ahora {len(E['abiertas'])}")
    ult_senal = 0
    while FIN is None or ahora() < FIN:
        try:
            dia = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if dia != E["dia"]:
                if E["dia"]: avisar(f"📊 resumen {E['dia']}: {E['pnl_dia']:+.2f} USD | abiertas {len(E['abiertas'])}")
                E["dia"], E["pnl_dia"] = dia, 0.0
            if ahora() - ult_senal >= SEG_SENAL: revisar_senales(E); ult_senal = ahora()
            vigilar(E); telegram_comandos(E); guardar(E)
        except Exception as e: log(f"error en el ciclo: {e}")
        time.sleep(SEG_PRECIO)
    guardar(E); log(f"fin de turno | abiertas {len(E['abiertas'])} | resultado del día {E['pnl_dia']:+.2f} USD")

if __name__ == "__main__": main()
