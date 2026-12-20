import pickle, json, numpy as np, pandas as pd
from scipy import stats as st
o = pickle.load(open("/tmp/sp/macd_pooled.pkl", "rb")); res = {}
for side, nm in [(1, "LONG"), (-1, "SHORT")]:
    for cn in ["zero", "base", "stress"]:
        t = o[("sig", cn)]; t = t[t.side == side]
        d = dict(n=len(t), mean=t.ret.mean(), median=t.ret.median(), win=(t.ret > 0).mean(), R=t.R.mean(), hold=t.bars.mean(), t=st.ttest_1samp(t.ret, 0).statistic)
        res[f"{nm}_{cn}"] = d; print(nm, cn, {k: round(v, 4) for k, v in d.items()})
    s = o[("sig", "base")]; s = s[s.side == side]
    rm = [o[("rand", k)].query("side==@side").ret.mean() for k in range(20)]
    R = pd.concat([o[("rand", k)].query("side==@side") for k in range(20)])
    d = dict(rand_mean=np.mean(rm), rand_sd=np.std(rm), rand_n=len(R) / 20, rand_win=(R.ret > 0).mean(), beats=sum(s.ret.mean() > x for x in rm),
             welch_t=st.ttest_ind(s.ret, R.ret, equal_var=False).statistic)
    res[f"{nm}_random"] = d; print("  random", {k: round(v, 4) for k, v in d.items()})
    s = s.assign(y=s.entry.dt.year); g = s.groupby("y").ret.agg(["count", "mean"])
    res[f"{nm}_years"] = g.round(4).reset_index().values.tolist(); print(g.round(4).T.to_string())
    for a, b in [("2000", "2017-12-31"), ("2018", "2027")]:
        x = s[(s.entry >= a) & (s.entry <= b)]; xr = R[(R.entry >= a) & (R.entry <= b)]
        d = dict(n=len(x), mean=x.ret.mean(), win=(x.ret > 0).mean(), rand_mean=xr.ret.mean(), welch_t=st.ttest_ind(x.ret, xr.ret, equal_var=False).statistic)
        res[f"{nm}_{a}"] = d; print("  ", a, b, {k: round(v, 4) for k, v in d.items()})
json.dump(res, open("pooled_results.json", "w"), indent=1, default=float)
