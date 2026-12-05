"""5-dic (Fran 12:52 UTC, caso P=NIS 8qaUqpEvLPLL7Yy8Qrh9U3Bm2XfQgaHRRSc3iDe7pump): re-medir con precios realistas las señales
SEG (consenso A en vivo) de Solana de datos/salidas_sombra.tsv. Baja por señal velas GT de 1 min (1000 min desde la señal) + 1 h (7 días).
Salida datos/estudios/seg_solana/velas.jsonl.gz {tok, sym, ts, pool, precio, vm, vh}. Reanudable, solo lectura."""
import csv, gzip, json, os, time, urllib.request, urllib.error
import glob
os.makedirs("datos/estudios/seg_solana", exist_ok=True)
SH = int(os.environ.get("SHARD", -1)); NS = int(os.environ.get("NSHARDS", 1)); FIN = time.time() + int(os.environ.get("SEGUNDOS", 10 ** 7))
OUT = "datos/estudios/seg_solana/velas.jsonl.gz" if SH < 0 else f"datos/estudios/seg_solana/velas_{SH:02d}.jsonl.gz"; hecho = set()
def _repara(fn):
    """5-dic: un corte deja el último bloque gzip truncado y todo lo que se agrega después queda ilegible; se reescribe limpio."""
    if not os.path.exists(fn): return
    ok = []
    try:
        for l in gzip.open(fn, "rt"): ok.append(l)
        return
    except Exception: pass
    with gzip.open(fn, "wt") as g:
        for l in ok:
            if l.endswith("\n"): g.write(l)
_repara(OUT)
for fn in glob.glob("datos/estudios/seg_solana/velas*.jsonl.gz"):
    try:
        for l in gzip.open(fn, "rt"):
            try: d = json.loads(l); hecho.add((d["tok"], d["ts"]))
            except ValueError: pass
    except Exception: pass
def get(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk-estudio", "Accept": "application/json"}), timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(8 * (i + 1))
        except Exception: time.sleep(4)
G = "https://api.geckoterminal.com/api/v2/networks/solana/pools/"
S = [r for r in csv.DictReader(open("datos/salidas_sombra.tsv"), delimiter="\t") if r["hip"] == "SEG" and r["cadena"] == "solana" and r["pool"]]
S.sort(key=lambda r: int(r["ts"]))
if SH >= 0: S = S[SH::NS]
f = gzip.open(OUT, "at")
for r in S:
    t0 = int(r["ts"]); k = (r["token"], t0)
    if k in hecho: continue
    if time.time() > FIN: break
    m = get(f"{G}{r['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={r['token']}&before_timestamp={t0 + 1000 * 60}"); time.sleep(2.1)
    h = get(f"{G}{r['pool']}/ohlcv/hour?aggregate=1&limit=200&currency=usd&token={r['token']}&before_timestamp={t0 + 7 * 86400}"); time.sleep(2.1)
    vm = sorted(x for x in ((m or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if x[0] >= t0 - 120)
    vh = sorted(x for x in ((h or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list", []) if x[0] >= t0 - 3600)
    f.write(json.dumps(dict(tok=r["token"], sym=r["sym"], ts=t0, pool=r["pool"], precio=r["precio"], vm=vm, vh=vh)) + "\n"); f.flush(); hecho.add(k)
f.close(); print("listo", len(hecho))
