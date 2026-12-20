"""Strategia MACD Luca su Iberdrola (IBE.MC, euro): come in TradingView (100% capitale), lati separati, costi,
confronto con Buy & Hold IBE e IBEX e con ingressi casuali (200 seed, stessa frequenza, filtro SMA200 e uscite)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from macd_bt import *
ibe = load("/tmp/bt/data/IBE.MC.json"); ibex = load("/tmp/bt/data/^IBEX.json")
s0 = str(ibe.index[260].date()) if ibe.index[0] > pd.Timestamp("2000-01-01") else "2001-01-01"
out = {"start": s0, "data_start": str(ibe.index[0].date())}
L, S, eL, eS, _ = signals(ibe, P0); w = ibe.index >= s0
rl, rs = L[w].sum() / eL[w].sum(), S[w].sum() / eS[w].sum()
for sides in ["L", "S", "LS"]:
    for cn in ["zero", "base", "stress"]:
        E, tr = run(ibe, sides=sides, start=s0, **COSTS[cn]); f = full(E, ibex.close.reindex(ibe.index).ffill(), tr)
        out[f"{sides}_{cn}"] = f
    E, tr = run(ibe, sides=sides, start=s0, **COSTS["base"])
    rr = []
    for sd in range(200):
        Er, trr = run(ibe, sides=sides, start=s0, rand=(rl, rs), seed=sd, **COSTS["base"]); rr.append((Er.iloc[-1] / Er.iloc[0], trr.ret.mean() if len(trr) else np.nan))
    fin = E.iloc[-1] / E.iloc[0]
    out[f"{sides}_rand"] = dict(pct_beaten=float(np.mean([fin > x[0] for x in rr])), rand_mean_trade=float(np.nanmean([x[1] for x in rr])))
    if sides == "LS": out["trades"] = tr.assign(entry=tr.entry.astype(str), exit=tr.exit.astype(str))[["side", "entry", "exit", "ret", "why", "bars"]].round(4).values.tolist()
for nm, x in [("BH_IBE", ibe), ("BH_IBEX", ibex)]:
    c = x.close[x.index >= s0]; out[nm] = full(c / c.iloc[0], ibex.close)
for k, v in out.items():
    if isinstance(v, dict): print(k, {a: round(b, 3) for a, b in v.items() if a in ["cagr", "sharpe", "mdd", "n", "win", "exp", "pf", "pct_beaten", "rand_mean_trade", "beta"]})
print(s0, out["data_start"])
for t in out["trades"]: print(t)
json.dump(out, open("iberdrola_results.json", "w"), indent=1, default=float)
