import sys, os, json, pickle, itertools
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import numpy as np, pandas as pd
from bt import load, stats
out = pickle.load(open("/tmp/g87/pooled.pkl", "rb"))
spy = load("/tmp/bt/data/SPY.json").close; urth = load("/tmp/bt/data/URTH.json").close
def pst(r, s="2001-01-01", e=None):
    r = r[s:e].astype(float); eq = (1 + r).cumprod() * 1e4; st = stats(eq)
    m = spy.pct_change().reindex(r.index).fillna(0); b = np.cov(r.to_numpy(), m.to_numpy().astype(float))[0, 1] / m.var()
    st["beta"] = b; st["alpha"] = (r.mean() - b * m.mean()) * 252
    return {k: round(float(v), 4) for k, v in st.items()}
def tst(tr):
    w = tr[tr.ret > 0]; L = tr[tr.ret <= 0]
    t = tr.ret.mean() / tr.ret.std() * np.sqrt(len(tr))
    return dict(n=len(tr), win=round(len(w) / len(tr), 3), exp=round(tr.ret.mean() * 100, 4), avg_win=round(w.ret.mean() * 100, 3),
                avg_loss=round(L.ret.mean() * 100, 3), pf=round(w.ret.sum() / -L.ret.sum(), 3), hold=round(tr.bars.mean(), 2), t=round(t, 1))
R = {}
for key in [("tv", c) for c in ["zero", "script", "base", "stress"]] + [("daily", c) for c in ["zero", "script", "base", "stress"]] + [("clean", "base"), ("clean_daily", "base")]:
    port, tr = out[key]; k = "/".join(key)
    R[k] = dict(p01=pst(port), p10=pst(port, "2010-01-01"), IS=pst(port, "2001-01-01", "2017-12-31"), OOS=pst(port, "2018-01-01"),
                all=tst(tr), long=tst(tr[tr.side > 0]), short=tst(tr[tr.side < 0]),
                why=tr.why.value_counts(normalize=True).round(3).to_dict(),
                trades_per_stock_year=round(len(tr) / (out[key][0].index.size / 252) / tr.tk.nunique(), 1),
                years=(1 + port).groupby(port.index.year).prod().sub(1).round(4).to_dict(),
                expo=round(float((tr.f * tr.bars).sum() / (out[key][0].index.size * tr.tk.nunique())), 3))
    for nm, (s, e) in dict(IS=("2001", "2017"), OOS=("2018", "2026")).items():
        x = tr[(tr.entry >= s) & (tr.entry <= e + "-12-31")]
        R[k][f"{nm}_long"] = tst(x[x.side > 0]); R[k][f"{nm}_short"] = tst(x[x.side < 0])
for base in ["rand", "rand_daily"]:
    rows = []
    for sd in range(20):
        port, tr = out[(base, sd)]
        rows.append(dict(cagr01=pst(port)["cagr"], sharpe01=pst(port)["sharpe"], exp=tr.ret.mean() * 100,
                         exp_long=tr[tr.side > 0].ret.mean() * 100, exp_short=tr[tr.side < 0].ret.mean() * 100))
    R[base] = pd.DataFrame(rows).describe().loc[["mean", "std", "min", "max"]].round(4).to_dict()
S = {}
for (m, k, v), (port, g) in out["sens"].items():
    S[f"{'tv' if m == 0 else 'daily'} {k}={v}"] = dict(cagr=pst(port)["cagr"], sharpe=pst(port)["sharpe"], mdd=pst(port)["mdd"],
        exp_long=round(g.loc[1, "mean"] * 100, 3), exp_short=round(g.loc[-1, "mean"] * 100, 3), n=int(g["count"].sum()))
R["sens"] = S
def bstat(c, s, e=None):
    x = c[s:e]; return {k: round(float(v), 4) for k, v in stats(x / x.iloc[0] * 1e4).items()}
R["SPY01"] = bstat(spy, "2001-01-01"); R["SPY10"] = bstat(spy, "2010-01-01"); R["URTH12"] = bstat(urth, "2012-03-01")
R["SPY_IS"] = bstat(spy, "2001-01-01", "2017-12-31"); R["SPY_OOS"] = bstat(spy, "2018-01-01")
json.dump(R, open("/mnt/project-files/backtest/g87/results.json", "w"), indent=1, default=str)
for k in ["tv/zero", "tv/script", "tv/base", "tv/stress", "daily/zero", "daily/script", "daily/base", "clean/base", "clean_daily/base"]:
    r = R[k]; print(k, "| 01:", {x: r["p01"][x] for x in ["cagr", "sharpe", "mdd", "beta", "alpha"]}, "| 10:", {x: r["p10"][x] for x in ["cagr", "sharpe", "mdd"]},
                    "| OOS:", {x: r["OOS"][x] for x in ["cagr", "sharpe"]})
    print("   all", r["all"]); print("   long", r["long"]); print("   short", r["short"]); print("   why", r["why"], "tr/stock/yr", r["trades_per_stock_year"], "expo", r["expo"])
    print("   IS L/S", r["IS_long"]["exp"], r["IS_short"]["exp"], "OOS L/S", r["OOS_long"]["exp"], r["OOS_short"]["exp"])
print("rand", json.dumps(R["rand"])); print("rand_daily", json.dumps(R["rand_daily"]))
for k, v in S.items(): print(k, v)
print("SPY01", R["SPY01"]); print("SPY10", R["SPY10"]); print("URTH12", R["URTH12"]); print("SPY IS", R["SPY_IS"]["cagr"], R["SPY_IS"]["sharpe"], "OOS", R["SPY_OOS"]["cagr"], R["SPY_OOS"]["sharpe"])
print("tv/base years", R["tv/base"]["years"])
