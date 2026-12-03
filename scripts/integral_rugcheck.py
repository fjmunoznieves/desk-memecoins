"""Creador, plataforma, holders actuales y tokens del creador (RugCheck) para los consensos del integral."""
import json, time, urllib.request
C = json.load(open("datos/estudios/integral/consensos_gt.json"))
OUT = "datos/estudios/integral/rugcheck.json"
try: R = json.load(open(OUT))
except Exception: R = {}
for tok in sorted({c[0] for c in C}):
    if tok in R and R[tok]: continue
    d = None
    for i in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.rugcheck.xyz/v1/tokens/{tok}/report", headers={"User-Agent": "desk-estudio"}), timeout=25)); break
        except Exception: time.sleep(5 * (i + 1))
    R[tok] = None if not d else {k: d.get(k) for k in ("creator", "creatorBalance", "totalHolders", "detectedAt", "launchpad", "deployPlatform", "graphInsidersDetected", "score_normalised", "rugged")} | {
        "creatorTokens": [(x.get("mint"), x.get("marketCap"), x.get("createdAt")) for x in (d.get("creatorTokens") or [])][:50],
        "top10": sum(float(h.get("pct") or 0) for h in (d.get("topHolders") or [])[:10]), "insiders": sum(1 for h in (d.get("topHolders") or []) if h.get("insider"))}
    json.dump(R, open(OUT, "w")); time.sleep(1.2)
print(len(R), sum(1 for v in R.values() if v))
