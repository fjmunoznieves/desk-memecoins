"""TEMÁTICA / NARRATIVA por token Solana (lista de 144, ítem 73: "estudiar cada token completo ... y la temática que lo impulsó").
Paper, solo estudio, sin regla nueva. Universo SIN sesgo de escaneo: todas las migraciones pump.fun de token objetivos
(datos/estudios/objetivos/sol_max_*.jsonl, período observado 17-dic..1-ene) con su MC máximo medido (velas GT 1 h).
Nombre y símbolo: DexScreener y, si no está, GeckoTerminal (datos/estudios/objetivos/sol_nombres.json).
Temática = palabras clave en nombre+símbolo (CRITERIO, lista fija abajo, escrita antes de mirar resultados).
CORRECCIÓN 1-ene (después de la 1.a corrida, se dice): "tate" casaba con "United States" -> palabras cortas con \b y la serie
"United States ..." (clones del mismo día) pasa a su propia temática. Es un ajuste hecho viendo el resultado: el "SÍ" de esa fila NO es prueba limpia.
Noticia = el nombre o símbolo coincide con un tema caliente de GDELT/Google (datos/h17_narrativas.tsv) visto en las 48 h antes de migrar.
Resultado por temática: % que llega a >= 300k y % que se queda < 100k, en mitad 1 (17-24 dic) y mitad 2 (25-dic..1-ene).
Una temática "separa" solo si en las dos mitades su % >= 300k supera al de todos por >= 1,5x con n >= 30 (criterio fijado antes)."""
import json, glob, re, collections, datetime as dt, os
T = {
 "politica": r"trump|maga|biden|elon|musk|kamala|vance|putin|obama|president|potus|melania|barron|doge",
 "animal": r"dog|doge|inu|shib|cat|kitty|meow|frog|pepe|monkey|ape|chimp|bear|bull|fish|bird|penguin|pengu|hippo|moo deng|goat|horse|rat|mouse|hamster|panda|fox|wolf|duck|pig",
 "ia_tecno": r"\bai\b|agent|gpt|grok|claude|openai|robot|bot\b|neural|quantum|tesla|spacex|apple|nvidia|google|meta\b|chip",
 "cripto_meta": r"pump|sol\b|solana|coin|moon|bitcoin|btc|eth|crypto|bonk|memecoin|degen|rug|jeet|hodl|lambo|wagmi|gm\b|chart|100x|1000x",
 "fiestas": r"christmas|xmas|santa|grinch|snow|elf|reindeer|new year|2027|holiday|gift|winter|noel",
 "persona_famosa": r"kanye|\bdrake\b|taylor|swift|mrbeast|kardashian|ronaldo|messi|lebron|snoop|diddy|andrew tate|\btate\b|ishowspeed|kai cenat|pewdiepie",
 "serie_united_states": r"united states|\busa\b|america",
 "comida": r"pizza|burger|taco|banana|apple|cookie|coffee|beer|wine|milk|cheese|bread|sushi|egg",
 "anime_juego": r"anime|waifu|naruto|goku|pokemon|pikachu|mario|zelda|minecraft|roblox|fortnite|gta|game|gamer",
 "chino_asia": r"[\u4e00-\u9fff]|chinese|china|japan|korea|\bcz\b|binance|bnb",
}
def tema(nom):
    s = (nom or "").lower(); r = [k for k, p in T.items() if re.search(p, s)]
    return r or ["otro"]
N = json.load(open("datos/estudios/objetivos/sol_nombres.json"))
H = []
for l in open("datos/h17_narrativas.tsv").read().splitlines()[1:]:
    x = l.split("\t")
    try: H.append((int(x[0]), x[2].lower()))
    except (ValueError, IndexError): pass
def noticia(nom, t):
    s = (nom or "").lower()
    for ts, tm in H:
        if t - 48 * 3600 <= ts <= t and len(tm) >= 4:
            ws = [w for w in re.split(r"\W+", tm) if len(w) >= 4]
            if ws and any(w in s for w in ws): return True
    return False
R = []
for f in glob.glob("datos/estudios/objetivos/sol_max_*.jsonl"):
    for l in open(f):
        j = json.loads(l)
        if "mint" not in j or j.get("mig_ts", 0) < 1797400000 or j.get("max_mc") is None: continue
        nm = N.get(j["mint"])
        if not nm: continue
        nom = f"{nm[0]} {nm[1]}"; t = j["mig_ts"]
        R.append(dict(m=j["mint"], nom=nom, t=t, mx=j["max_mc"], temas=tema(nom), news=noticia(nom, t)))
R.sort(key=lambda r: r["t"])
CORTE = dt.datetime(2026, 12, 25, 5).timestamp()
out = [f"TEMÁTICA por token Solana (pump.fun migrados 17-dic..1-ene, MC máx medido GT 1 h) | n con nombre {len(R)} de "
       f"{sum(1 for f in glob.glob('datos/estudios/objetivos/sol_max_*.jsonl') for l in open(f) if '\"mint\"' in l and json.loads(l).get('mig_ts',0) >= 1797400000)}",
       "Temática por palabras clave (criterio). Mitad 1 = 17-24 dic, mitad 2 = 25-dic..1-ene (hora Colombia). % >=300k y % <100k MEDIDOS.",
       "tema | m1 n | m1 >=300k | m1 <100k | m2 n | m2 >=300k | m2 <100k | ¿separa? (>=1,5x el total en las dos mitades, n>=30)"]
def fila(nom, X):
    a = [r for r in X if r["t"] < CORTE]; b = [r for r in X if r["t"] >= CORTE]
    p = lambda Y, c: 100 * sum(c(r["mx"]) for r in Y) / len(Y) if Y else 0
    return a, b, p(a, lambda v: v >= 3e5), p(a, lambda v: v < 1e5), p(b, lambda v: v >= 3e5), p(b, lambda v: v < 1e5)
a0, b0, A3, A1, B3, B1 = fila("todos", R)
out.append(f"TODOS | {len(a0)} | {A3:.1f} % | {A1:.1f} % | {len(b0)} | {B3:.1f} % | {B1:.1f} % | referencia")
G = collections.defaultdict(list)
for r in R:
    for tm in r["temas"]: G[tm].append(r)
    G["noticia GDELT 48 h" if r["news"] else "sin noticia"].append(r)
for k in sorted(G, key=lambda k: -len(G[k])):
    a, b, x3, x1, y3, y1 = fila(k, G[k])
    sep = "SÍ" if len(a) >= 30 and len(b) >= 30 and x3 >= 1.5 * A3 and y3 >= 1.5 * B3 else "no"
    out.append(f"{k} | {len(a)} | {x3:.1f} % | {x1:.1f} % | {len(b)} | {y3:.1f} % | {y1:.1f} % | {sep}")
out.append("")
out.append("Limitación: solo tokens con nombre en DexScreener/GT; tokens sin pool vivo a veces no tienen nombre (se dice el n). No hay plata en esta tabla:")
out.append("es la tasa de llegada; cualquier temática que separe tendría que pasar a regla con entrada, salida, -20 por rug, sin top3 y mitades (con OK de Fran).")
open("datos/estudios/integral/sol_tematica.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
