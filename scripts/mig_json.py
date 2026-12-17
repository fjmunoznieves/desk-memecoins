# Reconstruye migraciones_grabador.json y nacimientos_grabador.json desde la rama datos-solana-min (clon en /tmp/rama_solana).
# Uso: python3 scripts/mig_json.py <raíz del repo>. Lo usa migv.yml (17-dic); antes corría en el equipo de Claude (resumen diario 0c).
import json, gzip, glob, os, sys
D = sys.argv[1] + "/datos/estudios/solana_migraciones"
mig = json.load(open(f"{D}/migraciones_grabador.json")); nac = json.load(open(f"{D}/nacimientos_grabador.json"))
m0, n0 = len(mig), len(nac)
for f in sorted(glob.glob("/tmp/rama_solana/solana_min/*/*.jsonl.gz")):
    try:
        for l in gzip.open(f, "rt"):
            if '"migrate"' in l or '"create"' in l:
                e = json.loads(l); t = e.get("txType"); k = e.get("mint")
                if not k: continue
                if t == "migrate": mig.setdefault(k, e.get("t"))
                elif t == "create": nac.setdefault(k, e.get("t"))
    except Exception as x: print("error", f, x)
json.dump(mig, open(f"{D}/migraciones_grabador.json", "w")); json.dump(nac, open(f"{D}/nacimientos_grabador.json", "w"))
print(f"migraciones {m0}->{len(mig)}  nacimientos {n0}->{len(nac)}")
