"""Temperatura del mercado (3-dic, Fran OK). Baja series diarias gratis de DefiLlama (solo lectura).
Corre en GitHub (el sandbox de Claude no llega a llama.fi)."""
import json, time, urllib.request
OUT = "datos/estudios/temperatura/"
U = {
 "stable_solana": "https://stablecoins.llama.fi/stablecoincharts/Solana",
 "stable_bsc": "https://stablecoins.llama.fi/stablecoincharts/BSC",
 "dex_solana": "https://api.llama.fi/overview/dexs/Solana?excludeTotalDataChartBreakdown=true",
 "dex_bsc": "https://api.llama.fi/overview/dexs/BSC?excludeTotalDataChartBreakdown=true",
 "pumpfun_vol": "https://api.llama.fi/summary/dexs/pump.fun?dataType=dailyVolume",
 "pumpswap_vol": "https://api.llama.fi/summary/dexs/pumpswap?dataType=dailyVolume",
 "pumpfun_fees": "https://api.llama.fi/summary/fees/pump.fun?dataType=dailyRevenue",
 "letsbonk_vol": "https://api.llama.fi/summary/dexs/letsbonk.fun?dataType=dailyVolume",
 "fourmeme_vol": "https://api.llama.fi/summary/dexs/four.meme?dataType=dailyVolume",
 "bridges": "https://bridges.llama.fi/bridges?includeChains=true",
 "chains_tvl_solana": "https://api.llama.fi/v2/historicalChainTvl/Solana",
 "sol_precio": "https://coins.llama.fi/chart/coingecko:solana?start=1733011200&span=400&period=1d",
}
for k, u in U.items():
    try:
        d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "desk/1.0"}), timeout=60).read()
        open(OUT + k + ".json", "wb").write(d); print("ok", k, len(d))
    except Exception as e:
        print("falla", k, e)
    time.sleep(1)
