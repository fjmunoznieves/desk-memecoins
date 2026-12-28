"""28-dic (Fran: probar en el histórico de 180 días): CURVA LENTA en mig180. Regla fijada ANTES (igual que en 4-19 dic, idea gustaffsonKotte/qlo):
tiempo en la curva = migración − 1.ª firma de la cuenta bonding-curve (PDA ["bonding-curve", mint], programa pump). lenta >= 6 h, rápida < 20 min.
Entrada apertura 1.ª vela >= mig+60 s; TP x2 / piso −50 % / última vela (~16 h); costo 2,5 %; 20 USD; solo dex pumpswap.
Control: 1.000 sorteos del mismo tamaño. Por mes y mitades. Salida datos/estudios/mig180/curva180.json + curva180_resumen.txt"""
import json, gzip, glob, time, urllib.request, random, collections, datetime as dt, concurrent.futures as cf
from solders.pubkey import Pubkey
PUMP = Pubkey.from_string("6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P")
RPCS = ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"]
def rpc(m, p, k=[0]):
    for i in range(8):
        k[0] += 1; u = RPCS[k[0] % 2]
        try:
            q = urllib.request.Request(u, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "User-Agent": "desk-estudio"})
            r = json.load(urllib.request.urlopen(q, timeout=40))
            if "result" in r: return r["result"]
        except Exception: pass
        time.sleep(2 * (i + 1))
    return None
V = []
for f in sorted(glob.glob("datos/estudios/mig180/velas_*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        d = json.loads(l)
        if d.get("dex") == "pumpswap": V.append(d)
print("migraciones pumpswap con velas", len(V), flush=True)
T0 = time.time()
def curva(d):
    mig = float(d["mig_ts"])
    try: bc = str(Pubkey.find_program_address([b"bonding-curve", bytes(Pubkey.from_string(d["tok"]))], PUMP)[0])
    except Exception: return None
    antes = None; viejo = None
    for _ in range(12):
        opt = {"limit": 1000}
        if antes: opt["before"] = antes
        S = rpc("getSignaturesForAddress", [bc, opt])
        if S is None: return None
        if not S: return dict(nac=viejo, completo=True)
        bt = [s["blockTime"] for s in S if s.get("blockTime")]
        if bt: viejo = min(bt) if viejo is None else min(viejo, min(bt))
        if viejo is not None and viejo <= mig - 6 * 3600: return dict(nac=viejo, completo=False)   # ya es lenta
        antes = S[-1]["signature"]
        if len(S) < 1000: return dict(nac=viejo, completo=True)
    return dict(nac=viejo, completo=False)
def uno(d):
    if time.time() - T0 > 250 * 60: return None
    return curva(d)
with cf.ThreadPoolExecutor(4) as ex: C = list(ex.map(uno, V))
X = []
for d, c in zip(V, C):
    if not c or not c.get("nac"): continue
    mig = float(d["mig_ts"]); v = d["v"] if isinstance(d["v"], list) else json.loads(d["v"]); v = [x for x in v if x[0] >= mig + 60]
    if len(v) < 2 or not v[0][1]: continue
    p0 = v[0][1]; usd = None
    for x in v[1:]:
        if x[3] <= 0.5 * p0: usd = 20 * 0.5 * 0.975 - 20; break
        if x[2] >= 2 * p0: usd = 20 * 2 * 0.975 - 20; break
    if usd is None: usd = 20 * v[-1][4] / p0 * 0.975 - 20
    X.append(dict(tok=d["tok"], curva_h=(mig - c["nac"]) / 3600, usd=usd, mx=max(x[2] for x in v) / p0, t=mig))
json.dump(X, open("datos/estudios/mig180/curva180.json", "w"))
L = []
def p(s): L.append(s); print(s, flush=True)
def rep(n, A):
    u = [a["usd"] for a in A]; M = collections.defaultdict(float); h = sorted(A, key=lambda a: a["t"]); m = len(h) // 2
    for a in A: M[dt.datetime.utcfromtimestamp(a["t"]).strftime("%Y-%m")] += a["usd"]
    p(f"{n}: n {len(A)} | x2 {100*sum(a['mx']>=2 for a in A)/max(len(A),1):.1f} % | ganancias {sum(x for x in u if x>0):+.0f} / pérdidas {sum(x for x in u if x<=0):+.0f} | neto {sum(u):+.0f} | sin top3 {sum(sorted(u)[:-3]):+.0f} | mitades {sum(a['usd'] for a in h[:m]):+.0f}/{sum(a['usd'] for a in h[m:]):+.0f} | meses + {sum(v>0 for v in M.values())}/{len(M)} " + str({k: round(v) for k, v in sorted(M.items())}))
p(f"CURVA LENTA en 180 días (mig180, pumpswap) | regla fijada antes | con edad de curva {len(X)}/{len(V)}")
Lt = [a for a in X if a["curva_h"] >= 6]
rep("TODAS", X); rep("LENTAS >= 6 h", Lt); rep("rápidas < 20 min", [a for a in X if a["curva_h"] < 1/3]); rep("medias", [a for a in X if 1/3 <= a["curva_h"] < 6])
random.seed(7)
if Lt:
    S = [sum(a["usd"] for a in random.sample(X, len(Lt))) for _ in range(1000)]; s = sum(a["usd"] for a in Lt)
    p(f"AZAR mismo tamaño: mediana {sorted(S)[500]:+.0f} | sorteos >= lentas {sum(x >= s for x in S)/10:.1f} %")
open("datos/estudios/mig180/curva180_resumen.txt", "w").write("\n".join(L) + "\n")
