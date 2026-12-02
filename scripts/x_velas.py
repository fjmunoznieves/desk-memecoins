# Estudio X (Fran 2-dic, simulación aprobada 21:38 UTC): guarda velas de 1 minuto (36 h desde el pool) de los tokens
# del cruce, para simular entradas tras posts de X con las salidas del desk. Solo lectura (GeckoTerminal gratis).
import gzip, json, glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from x_cruce import get
import csv
D = "datos/estudios/x"

def main():
    shard, n = int(os.environ.get("SHARD", "0")), int(os.environ.get("NSHARDS", "1"))
    horas = int(os.environ.get("HORAS", "36"))
    pools = {r["token"]: r for r in csv.DictReader(open("datos/estudios/creadores/pools.tsv"), delimiter="\t")}
    toks = sorted({json.loads(l)["token"] for f in glob.glob(f"{D}/cruce_*.jsonl") for l in open(f) if json.loads(l).get("velas", 0) >= 5})
    mine = [t for k, t in enumerate(toks) if k % n == shard]
    os.makedirs(f"{D}/velas", exist_ok=True)
    out = f"{D}/velas/velas_{shard:02d}.jsonl.gz"
    hechos = set()
    if os.path.exists(out):
        hechos = {json.loads(l)["token"] for l in gzip.open(out, "rt")}
    f = gzip.open(out, "at")
    for k, t in enumerate(mine):
        if t in hechos: continue
        pool = pools[t]["pool"]; t0 = int(float(pools[t]["creado"])) // 1000; fin = t0 + horas * 3600
        velas, antes = [], fin + 60
        while antes > t0:
            d = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute"
                    f"?aggregate=1&limit=1000&currency=usd&token=base&before_timestamp={antes}")
            l = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            time.sleep(2.1)
            if not l: break
            velas += l; antes = min(c[0] for c in l)
            if len(l) < 1000: break
        velas = sorted({c[0]: c for c in velas if t0 - 60 <= c[0] <= fin}.values())
        v = [[int(c[0])] + [float(f"{x:.6g}") for x in c[1:5]] + [round(c[5], 1)] for c in velas]
        f.write(json.dumps({"token": t, "t0": t0, "v": v}) + "\n")
        if k % 10 == 0: f.flush(); print(f"velas {k}/{len(mine)}", flush=True)
    f.close()

if __name__ == "__main__":
    main()
