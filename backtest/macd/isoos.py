"""In-sample 2001-2017 / out-of-sample 2018-2026 e walk-forward annuale del portafoglio N=10 (costi base) vs ingressi casuali e SPY."""
import sys, os, pickle, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from portfolio import *
names, A, last, cal = pickle.load(open("/tmp/sp/macd_prep.pkl", "rb")); spy = load("/tmp/bt/data/SPY.json")
w = cal >= pd.Timestamp("2001-01-01"); rl = A["L"][w].sum() / A["eL"][w].sum(); rs = A["S"][w].sum() / A["eS"][w].sum()
out = {}
for sides in ["L", "S", "LS"]:
    for nm, a, b in [("IS", "2001-01-01", "2017-12-31"), ("OOS", "2018-01-01", None)]:
        E, tr, _ = simulate(cal, A, last, N=10, sides=sides, start=a, end=b, **COSTS["base"]); f = full(E / E.iloc[0], spy.close)
        rr = [full(*(lambda e: (e / e.iloc[0], spy.close))(simulate(cal, A, last, N=10, sides=sides, start=a, end=b, rand=(rl, rs), seed=s, **COSTS["base"])[0])) for s in range(10)]
        sc = spy.close[(spy.index >= a) & ((spy.index <= b) if b else True)]; fs = full(sc / sc.iloc[0], spy.close)
        out[f"{sides}_{nm}"] = dict(cagr=f["cagr"], sharpe=f["sharpe"], mdd=f["mdd"], rand_cagr=np.mean([x["cagr"] for x in rr]), rand_sharpe=np.mean([x["sharpe"] for x in rr]),
                                     beats=sum(f["cagr"] > x["cagr"] for x in rr), spy_cagr=fs["cagr"], spy_sharpe=fs["sharpe"], spy_mdd=fs["mdd"])
        print(sides, nm, {k: round(float(v), 3) for k, v in out[f"{sides}_{nm}"].items()}, flush=True)
# rendimento per anno (portafoglio long N10 e long/short) vs SPY
keep = pickle.load(open("/tmp/sp/macd_port_keep.pkl", "rb"))
yr = pd.DataFrame({k: keep[k][0].resample("YE").last().pct_change() for k in ["N10_L_base", "N10_LS_base"]})
yr["SPY"] = spy.close.resample("YE").last().pct_change(); yr = yr.loc["2002":]
yr.index = yr.index.year; print(yr.round(3).to_string()); out["yearly"] = yr.round(4).reset_index().values.tolist()
json.dump(out, open("isoos_results.json", "w"), indent=1, default=float)
