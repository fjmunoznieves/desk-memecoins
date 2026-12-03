"""Consenso A en vivo (16-nov, pedido por Fran tras ver KNIGHT, WIZARD, mihao…). Solo aviso y registro paper; no cambia reglas.

En cada escaneo y reloj vigila las compras nuevas de las 227 billeteras A sin bots (watch_solana.py con su propia lista
y estado). Si 2 o más OPERADORES A distintos (no billeteras) compran el mismo token en 72 h, sin importar edad ni pool:
  - lo agrega a datos/seguimiento.tsv (entrada en sombra a precio de ese momento; fotos de saldos + salida "copiar A"),
  - lo deja en datos/consenso_pendientes.json para que alerta_issue.py abra el aviso (issue) con GH_TOKEN.
Excluye tokens enormes (MC > 100 M USD: SOL, PUMP, acciones tokenizadas grandes, etc.).
"""
import csv, json, os, subprocess, sys, time, urllib.request
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from operadores import mapa

LOG = "datos/consenso_A_compras.tsv"
SEG = "datos/seguimiento.tsv"
PEND = "datos/consenso_pendientes.json"
CAMPOS_SEG = ["ts", "hora_utc", "token", "sym", "precio", "billeteras", "nota"]
VENTANA, MC_MAX, SOL_MIN, LIQ_MIN = 72 * 3600, 100e6, 0.1, 10000  # 16-nov: sin liquidez mínima salían tokens muertos de 2 mil de MC


def leer(f):
    return list(csv.DictReader(open(f), delimiter="\t")) if os.path.exists(f) else []


def avisar():
    if not os.path.exists(PEND):
        return
    nuevas = json.load(open(PEND))
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not nuevas or not repo:
        return
    cuerpo = "\n".join(f"- **{a['sym']}** `{a['token']}`: {a['n_oper']} operadores A ({a['operadores']}), MC {a['mc']:,} USD, "
                       f"liq {a['liq']:,} USD, edad {a['edad_d']} d, pool contra {a['quote']}. https://dexscreener.com/solana/{a['token']}"
                       for a in nuevas)
    r = subprocess.run(["gh", "issue", "create", "--repo", repo, "--title", f"[registro, no entrada] Consenso A: {', '.join(a['sym'] for a in nuevas)[:80]}",
                        "--body", cuerpo + "\n\nPunto de seguimiento, no es entrada. Queda como entrada en sombra (paper)."], check=False)
    if r.returncode == 0:
        os.remove(PEND)


NOTA_ESC = "consenso A escucha en vivo"


def precio_gt(pool, token, ts):
    """Apertura de la vela GT de 1 min que contiene ts (o la primera después, hasta 3 min). None si no hay."""
    if not pool: return None
    for intento in range(3):
      try:
        u = (f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute"
             f"?aggregate=1&limit=10&currency=usd&token={token}&before_timestamp={int(ts) + 240}")
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-consenso", "Accept": "application/json"}), timeout=25))
        time.sleep(2.1)
        for c in sorted(d["data"]["attributes"]["ohlcv_list"]):
            if c[0] + 60 > ts and c[0] <= ts + 180 and c[1] > 0:
                return float(c[1])
        return None
      except Exception as ex:
        print("consenso escucha: GT falló", str(pool)[:8], str(ex)[:60], file=sys.stderr)
        time.sleep(10 * (intento + 1))
    return None


def desde_escucha():
    """29-nov (Fran OK): la escucha ve cada compra A en vivo, pero el consenso de arriba solo cuenta saldos en el escaneo y las A
    salen en segundos (27 de 36 tokens con 2+ A que hicieron x2 del 25-29 nov nunca entraron). Las filas C_consenso de la escucha
    (2.º operador A distinto que compra) se registran en seguimiento con su hora y precio de ese momento. Solo medición, sin aviso."""
    import glob
    ya = {r["token"] for r in leer(SEG) if str(r.get("nota") or "").startswith(NOTA_ESC)}
    lim = time.time() - 48 * 3600
    cand = {}
    for ruta in sorted(glob.glob("datos/escucha/ev_*.tsv")):
        if os.path.basename(ruta)[3:11] < time.strftime("%Y%m%d", time.gmtime(lim)): continue   # no usar mtime (checkout)
        for l in open(ruta, errors="replace"):
            if "\tC_consenso\t" not in l: continue
            c = l.rstrip("\n").split("\t")
            try: ts = float(c[0]); psol = float(c[7])
            except (ValueError, IndexError): continue
            if ts >= lim: cand.setdefault(c[6], (ts, psol, c[5], c[4]))
    if not cand:
        print("consenso escucha: 0 filas C_consenso en 48 h"); return
    pares = {}
    for k in list(cand):   # clave = mint (curva pump.fun) o pool (PumpSwap)
        try:
            u = f"https://api.dexscreener.com/latest/dex/pairs/solana/{k}" if not k.endswith("pump") else f"https://api.dexscreener.com/tokens/v1/solana/{k}"
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-consenso"}), timeout=25))
            ps = d if isinstance(d, list) else (d.get("pairs") or ([d["pair"]] if d.get("pair") else []))
            if ps: pares[k] = ps[0]
        except Exception as ex:
            print("consenso escucha: dexscreener falló", k[:8], str(ex)[:60], file=sys.stderr)
        time.sleep(0.3)
    filas, sin = [], 0
    for k, (ts, psol, nops, w) in cand.items():
        p = pares.get(k)
        if not p: sin += 1; continue
        t = p["baseToken"]["address"]
        if t in ya: continue
        pu, pn = float(p.get("priceUsd") or 0), float(p.get("priceNative") or 0)
        if not pu or not pn: sin += 1; continue
        ya.add(t)
        precio = psol * pu / pn; nota = f"{NOTA_ESC}: {nops}"
        # 3-dic (arreglo de medición): el precio de la escucha sale mal en algunos pools (decimales/quote no WSOL; GROKTIMUS 11x,
        # Peepleware 11x por debajo de todo el rango del minuto). Se usa la apertura de la vela GT de 1 min de ese momento.
        pgt = precio_gt(p.get("pairAddress"), t, ts)
        if pgt:
            nota += f"; precio GT (escucha {precio:.4g}, x{precio / pgt:.2f})"; precio = pgt
        else:
            nota += "; precio escucha sin verificar"
        filas.append(dict(ts=int(ts), hora_utc=time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts)), token=t, sym=p["baseToken"]["symbol"],
                          precio=f"{precio:.10g}", billeteras=w, nota=nota))
    if filas:
        nuevo = not os.path.exists(SEG)
        with open(SEG, "a", newline="") as f:
            wr = csv.DictWriter(f, CAMPOS_SEG, delimiter="\t")
            if nuevo: wr.writeheader()
            wr.writerows(filas)
    print(f"consenso escucha: {len(cand)} filas C_consenso en 48 h, {len(filas)} nuevas en seguimiento, {sin} sin par en DexScreener")


def main():
    if os.environ.get("GH_TOKEN") and not os.environ.get("HELIUS_API_KEY"):
        avisar(); return
    try: desde_escucha()
    except Exception as ex: print("consenso escucha falló:", ex, file=sys.stderr)
    e = dict(os.environ, ES_H23="1", WL_FILE="datos/watchlist_A_oper.tsv", ST_FILE="datos/consenso_A_estado.json",
             LOG_FILE=LOG, AL_FILE="datos/consenso_A_wl.json", CARTERA="1")  # 16-nov: foto de cartera (Fran, freno Helius)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "watch_solana.py")], env=e, check=False)
    m = mapa()
    ahora = int(time.time())
    por = defaultdict(dict)
    todas = defaultdict(lambda: defaultdict(set))  # token -> operador -> billeteras  # token -> operador -> (billetera, ts)
    for r in leer(LOG):
        if ahora - int(r["ts"]) > VENTANA or float(r.get("sol_gastado") or 0) < SOL_MIN:
            continue
        op, bot = m.get(r["billetera"], (r["billetera"][:6], False))
        if not bot:
            por[r["token"]].setdefault(op, (r["billetera"], int(r["ts"])))
            todas[r["token"]][op].add(r["billetera"])
    ya, ya_vend = set(), set()
    for r in leer(SEG):
        nota = str(r.get("nota") or "")
        if nota.startswith(NOTA_ESC): continue   # registro de la escucha: no bloquea el aviso de consenso del escaneo
        (ya_vend if nota.startswith("consenso A ya vendieron") else ya).add(r["token"])
    cand = [t for t, d in por.items() if len(d) >= 2 and t not in ya]
    if not cand:
        print(f"consenso A: {len(por)} tokens comprados en 72 h, 0 nuevos con 2+ operadores"); return
    info = {}
    for i in range(0, len(cand), 30):
        try:
            req = urllib.request.Request("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(cand[i:i + 30]), headers={"User-Agent": "desk-consenso"})
            for p in json.load(urllib.request.urlopen(req, timeout=25)):
                a = p["baseToken"]["address"]
                if a not in info or ((p.get("liquidity") or {}).get("usd") or 0) > ((info[a].get("liquidity") or {}).get("usd") or 0):
                    info[a] = p
        except Exception as ex:
            print("dexscreener falló:", ex, file=sys.stderr)
    hora = time.strftime("%Y-%m-%d %H:%M", time.gmtime(ahora))
    filas, avisos = [], []
    for t in cand:
        p = info.get(t)
        if not p:
            continue
        mc = p.get("marketCap") or p.get("fdv") or 0
        if not mc or mc > MC_MAX or ((p.get("liquidity") or {}).get("usd") or 0) < LIQ_MIN:
            continue
        d = por[t]
        # 16-nov (casos COGE, Zelleinu, Lemon…): solo avisa si 2+ operadores SIGUEN dentro (saldo real ≥20 USD, Helius)
        from vigila_sostenidas import saldo_usd
        precio = float(p.get("priceUsd") or 0)
        vivos = {}
        for op, ws in todas[t].items():
            for w in sorted(ws)[:5]:
                u = saldo_usd(w, t, precio); time.sleep(0.12)
                if u is not None and u >= 20:
                    vivos[op] = (w, d[op][1]); break
        if len(vivos) < 2:
            if t in ya_vend: continue   # ya registrado; si luego 2+ siguen dentro, igual avisa
            # 29-nov (Fran OK "punto 3"): este filtro dejó fuera a Huss (13 operadores A), MoonBoy y Snowball. Ya no se descarta:
            # se registra en seguimiento (SEG lo mide en salidas.py) marcado "ya vendieron", sin aviso, para medir si el filtro sirve.
            print(f"consenso A (ya vendieron, se registra sin aviso): {p['baseToken']['symbol']} {t} {len(d)} operadores, {len(vivos)} siguen dentro")
            filas.append(dict(ts=ahora, hora_utc=hora, token=t, sym=p["baseToken"]["symbol"], precio=p.get("priceUsd") or "",
                              billeteras=",".join(sorted(next(iter(sorted(todas[t][op])), "") for op in d)),
                              nota=f"consenso A ya vendieron: {len(d)} operadores, {len(vivos)} siguen dentro"))
            continue
        d = vivos
        filas.append(dict(ts=ahora, hora_utc=hora, token=t, sym=p["baseToken"]["symbol"], precio=p.get("priceUsd") or "",
                          billeteras=",".join(w for w, _ in d.values()), nota=f"consenso A en vivo: {len(d)} operadores"))
        avisos.append(dict(token=t, sym=p["baseToken"]["symbol"], n_oper=len(d), operadores=", ".join(sorted(d)), mc=round(mc),
                           liq=round((p.get("liquidity") or {}).get("usd") or 0), quote=p["quoteToken"]["symbol"],
                           edad_d=round((ahora * 1000 - (p.get("pairCreatedAt") or ahora * 1000)) / 8.64e7, 1)))
        print(f"CONSENSO A: {p['baseToken']['symbol']} {t} {len(d)} operadores ({', '.join(sorted(d))})")
    if filas:
        nuevo = not os.path.exists(SEG)
        with open(SEG, "a", newline="") as f:
            w = csv.DictWriter(f, CAMPOS_SEG, delimiter="\t")
            if nuevo: w.writeheader()
            w.writerows(filas)
        previo = json.load(open(PEND)) if os.path.exists(PEND) else []
        json.dump(previo + avisos, open(PEND, "w"), indent=1)
    if os.environ.get("GITHUB_ACTIONS"):
        subprocess.run(["git", "add", SEG, LOG, "datos/consenso_A_estado.json"] + [f for f in ("datos/liquidez_seguimiento.tsv", "datos/h25_sombra.tsv", "datos/h26_sombra.tsv", "datos/h27_sombra.tsv", "datos/h29_sombra.tsv", "datos/h30_sombra.tsv", "datos/h31_sombra.tsv", "datos/h31p_sombra.tsv", "datos/h32_sombra.tsv", "datos/h31s_sombra.tsv", "datos/universo_escaneos.tsv", "datos/ath_cache.json", "datos/imitadores.tsv", "datos/bundles_eventos.tsv", "datos/bundle_grupos.tsv", "datos/elite.tsv") if os.path.exists(f)] + (["datos/consenso_A_ventas.tsv"] if os.path.exists("datos/consenso_A_ventas.tsv") else []), check=False)
    print(f"consenso A: {len(filas)} avisos nuevos")


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        print("consenso A falló (no afecta el escaneo):", ex, file=sys.stderr)
