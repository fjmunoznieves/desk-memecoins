"""Meta del momento (3-dic, Fran OK). Paper, solo lectura. Estudio, no regla.
Universo: tokens con pool del estudio de creadores (vector_profundo: tokens que tocaron nuestras billeteras).
Tema por nombre+ticker con listas de palabras (criterio). Ganador = mc_max >= 500k.
Meta del día d = tema con mayor 'lift' (participación en ganadores / participación en lanzados) en d-V..d-1,
contando solo ganadores cuyo día de máximo es < d (sin mirar el futuro).
Prueba: tokens creados en d del tema líder vs el resto -> % que llega a 500k / 1M. Mitades por fecha."""
import csv, glob, json, re, collections, datetime as dt, sys
TEMAS = {
 "animal": r"dog|doge|inu|shib|cat\b|cats|kitty|kitten|meow|frog|pepe|monkey|ape\b|apes|chimp|gorilla|peng|hamster|bear\b|bull\b|fish|bird|duck|goat|horse|pig\b|piggy|rat\b|mouse|wolf|fox\b|tiger|lion|panda|rabbit|bunny|hippo|moo ?deng|capy|otter|seal|whale|shark|crab|snail|turtle|owl|bee\b|ant\b|cow\b|sheep|dragon|puppy|pup\b|corgi|shiba|bonk|wif\b|popcat|giraffe|koala|sloth|raccoon|squirrel|lobster|octo|chicken|chick",
 "ia_agente": r"\bai\b|ai$|^ai|gpt|agent|\bbot\b|bots\b|neural|llm|grok|claude|openai|robot|\bagi\b|compute|quant|gemini|deepseek|sentient|algo\b|cyber|virtual|autonom|machine|intellig|model\b|\bxai\b|chatbot",
 "politica": r"trump|maga|biden|vance|melania|barron|president|kamala|election|elect|republic|democrat|congress|senat|putin|zelensk|\bmilei|america|usa\b|patriot|tariff|white ?house|epstein|kirk|obama|desantis|rfk",
 "elon_x": r"elon|musk|tesla|spacex|\bx\.com|starship|neuralink|\bdoge(gov)?\b|grok|lil ?x|marvin",
 "celebridad": r"kanye|\bye\b|taylor|swift|drake|diddy|ansem|mrbeast|beast|snoop|kardashian|bieber|rihanna|messi|ronaldo|lebron|jordan|tate|logan|paul|ishowspeed|speed|kai cenat|hawk ?tuah|buffett|saylor|cz\b|vitalik|toly|sbf|pope|king|queen|prince|celebrity|famous|rapper|singer",
 "religion": r"jesus|god\b|christ|bible|church|allah|buddha|angel|devil|satan|heaven|hell\b|holy|pray|saint|messiah",
 "asia": r"[一-鿿぀-ヿ가-힯]|china|chinese|japan|korea|\bcn\b|binance|\bbnb\b|\bcz\b|asia",
 "internet_meme": r"chad|wojak|sigma|based|rizz|skibidi|brainrot|gigachad|npc|meme|troll|cope|seethe|retard|autis|fart|butt|poop|shit|cum|piss|goon|gyat|aura|mog|looksmax|italian|tung|sahur|bombardiro|lol\b|lmao|bruh|wtf|fuck|degen|cto\b|retardio|useless|nothing",
 "cripto_mercado": r"sol\b|solana|pump|coin\b|btc|bitcoin|\beth\b|ether|crypto|moon|1000x|100x|million|billion|money|cash|dollar|usd|stable|gold|silver|oil|stock|stonk|nasdaq|fed\b|rate|bank|whale|rich|wealth|lambo|hodl|bags",
 "comida": r"burger|pizza|coffee|banana|sushi|taco|food|eat|bread|cheese|cake|cookie|donut|apple|milk|beer|wine|candy|chips|fries|noodle|rice|egg\b|bacon|steak",
 "juego_anime": r"game|gaming|anime|manga|pixel|pokemon|mario|sonic|nintendo|minecraft|roblox|robux|fortnite|naruto|goku|waifu|kawaii|chibi|toy\b|lego|cartoon|disney",
 "persona_pais": r"\bman\b|guy\b|girl|boy\b|kid\b|baby|dad|mom|wife|husband|grandpa|grandma|uncle|bro\b|homie|gang|army|nation|country|world|city|land\b",
}
TEMAS = {k: re.compile(v, re.I) for k, v in TEMAS.items()}
def temas(txt):
    t = [k for k, r in TEMAS.items() if r.search(txt)]
    return t or ["otros"]

P = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t") if r.get("creado")}
A = {}
for f in glob.glob("datos/estudios/creadores/ath_*.tsv"):
    for r in csv.DictReader(open(f), delimiter="\t"): A[r["token"]] = r
NOM = json.load(open("datos/estudios/meta/nombres.json"))
DESDE = dt.date(2025, 12, 1)
T = []
for t, r in P.items():
    if t not in A or not A[t].get("mc_max"): continue
    d = dt.datetime.fromtimestamp(int(r["creado"]) // 1000, dt.UTC).date()
    if d < DESDE: continue
    n = NOM.get(t) or ["", r["sym"]]
    txt = f"{n[0]} {n[1]} {r['sym']}"
    mx = float(A[t]["mc_max"]); md = dt.datetime.fromtimestamp(int(float(A[t]["max_dia"])), dt.UTC).date()
    T.append(dict(t=t, d=d, md=md, mx=mx, g=mx >= 5e5, g1=mx >= 1e6, tem=temas(txt), sym=r["sym"], pump=t.endswith("pump"), nom=n[0]))
out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))
p(f"Universo: {len(T)} tokens con pool creados desde {DESDE} (pump {sum(x['pump'] for x in T)}). Base >=500k {sum(x['g'] for x in T)/len(T):.1%}, >=1M {sum(x['g1'] for x in T)/len(T):.1%}")
p(f"Con nombre DexScreener: {sum(1 for x in T if x['nom'])}; resto solo ticker.")
p("\n1) Tema estático (todo el período): n, % >=500k, % >=1M")
ct = collections.defaultdict(list)
for x in T:
    for k in x["tem"]: ct[k].append(x)
for k, v in sorted(ct.items(), key=lambda kv: -len(kv[1])):
    p(f"  {k:15s} n {len(v):5d}  >=500k {sum(y['g'] for y in v)/len(v):5.1%}  >=1M {sum(y['g1'] for y in v)/len(v):5.1%}")

def prueba(V, MINW, solo_pump=False):
    X = [x for x in T if x["pump"] or not solo_pump]
    pord = collections.defaultdict(list)
    for x in X: pord[x["d"]].append(x)
    dias = sorted(pord)
    res = {"lider": [], "resto": []}; lideres = collections.Counter(); hist = []
    for d in dias:
        if d < DESDE + dt.timedelta(days=V): continue
        win = [x for x in X if d - dt.timedelta(days=V) <= x["d"] < d]
        gw = [x for x in win if x["g"] and x["md"] < d]
        if len(gw) < MINW: continue
        cl = collections.Counter(k for x in win for k in x["tem"]); cg = collections.Counter(k for x in gw for k in x["tem"])
        best = None; bl = 0
        for k in cg:
            if k == "otros" or cg[k] < 3: continue
            lift = (cg[k] / len(gw)) / (cl[k] / len(win))
            if lift > bl: best, bl = k, lift
        if not best: continue
        lideres[best] += 1; hist.append((d, best, round(bl, 2)))
        for x in pord[d]:
            res["lider" if best in x["tem"] else "resto"].append(x)
    return res, lideres, hist
p("\n2) Meta dinámico: tema líder de los últimos V días (lift en ganadores ya conocidos) vs tokens nuevos del día")
for solo_pump in (False, True):
    for V in (3, 7, 14):
        res, lid, hist = prueba(V, 5, solo_pump)
        L, R = res["lider"], res["resto"]
        if not L: continue
        mitad = sorted({x["d"] for x in L + R}); corte = mitad[len(mitad)//2]
        f = lambda s, k="g": f"{sum(y[k] for y in s)/len(s):5.1%}" if s else "  -  "
        p(f"  {'pump' if solo_pump else 'todos'} V={V:2d}: líder n {len(L):4d} >=500k {f(L)} >=1M {f(L,'g1')} | resto n {len(R):5d} >=500k {f(R)} >=1M {f(R,'g1')}"
          f" | m1 líder {f([x for x in L if x['d']<corte])} resto {f([x for x in R if x['d']<corte])}"
          f" | m2 líder {f([x for x in L if x['d']>=corte])} resto {f([x for x in R if x['d']>=corte])}")
        p(f"      líderes más frecuentes: {lid.most_common(6)}")
res, lid, hist = prueba(7, 5, True)
p("\n3) Meta de los últimos 14 días (pump, V=7):")
for d, k, l in hist[-14:]: p(f"  {d} {k} lift {l}")
p("\nAviso: universo = tokens que tocaron nuestras billeteras (no todos los lanzamientos); temas por palabras (criterio); mc_max de por vida.")
txt = "\n".join(out); print(txt); open("datos/estudios/meta/resultado_3dic.txt", "w").write(txt + "\n")

# 4) Control de confusión: ¿el tema líder gana más que ESE MISMO tema en días en que no lidera?
out2 = ["\n4) Control: tokens del tema cuando es líder vs mismo tema cuando no lidera (mismo período)"]
for solo_pump in (False, True):
    for V in (3, 7):
        res, lid, hist = prueba(V, 5, solo_pump)
        dl = {d: k for d, k, _ in hist}
        L = res["lider"]; dias = set(dl)
        X = [x for x in T if (x["pump"] or not solo_pump) and x["d"] in dias]
        N = [x for x in X if dl[x["d"]] not in x["tem"] and any(k in lid for k in x["tem"] if k != "otros")]
        # mismo tema no líder: para cada tema líder k, tokens con k en días con otro líder
        same = [x for x in X if any(k in x["tem"] and dl[x["d"]] != k for k in lid)]
        fm = lambda s, k="g": f"{sum(y[k] for y in s)/len(s):5.1%} (n {len(s)})" if s else "-"
        corte = sorted(dias)[len(dias)//2]
        out2.append(f"  {'pump' if solo_pump else 'todos'} V={V}: líder {fm(L)} | mismo tema sin liderar {fm(same)}"
                    f" | m1 {fm([x for x in L if x['d']<corte])} vs {fm([x for x in same if x['d']<corte])}"
                    f" | m2 {fm([x for x in L if x['d']>=corte])} vs {fm([x for x in same if x['d']>=corte])}")
        for k, _ in lid.most_common(3):
            a = [x for x in L if k in x["tem"]]; b = [x for x in X if k in x["tem"] and dl[x["d"]] != k]
            out2.append(f"      {k}: líder {fm(a)} vs no líder {fm(b)}")
print("\n".join(out2)); open("datos/estudios/meta/resultado_3dic.txt", "a").write("\n".join(out2) + "\n")
