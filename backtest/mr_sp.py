import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mr import *
from universe import load_universe
U, rep = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
m = pd.read_csv("/tmp/sp/members.csv"); gone = set(m[m.end_date.notna()].ticker) - set(m[m.end_date.isna()].ticker)
def pool(**kw):
    rows = []
    for tk, (df, al) in U.items():
        _, t, _ = run_mr(df, allowed=al, **kw)
        if len(t): t["ticker"] = tk; rows.append(t[["entry_date", "ret", "bars", "why", "ticker"]])
    T = pd.concat(rows, ignore_index=True); T["year"] = pd.to_datetime(T.entry_date).dt.year; return T
R = {}
T = pool(); T.to_pickle("/tmp/sp/mr_trades.pkl")
def summ(T):
    w = T[T.ret > 0]; L = T[T.ret <= 0]; yr = T.groupby("year").ret.mean()
    return dict(n=len(T), win=len(w) / len(T), exp=T.ret.mean(), avg_win=w.ret.mean(), avg_loss=L.ret.mean(), pf=w.ret.sum() / -L.ret.sum(),
                hold=T.bars.mean() + 1, worst=T.ret.min(), years_neg=int((yr < 0).sum()), t_years=yr.mean() / (yr.std() / np.sqrt(len(yr))))
R["base"] = summ(T); R["yearly"] = T.groupby("year").ret.mean().round(4).to_dict()
R["IS"] = summ(T[T.year <= 2018]); R["OOS"] = summ(T[T.year >= 2019])
R["gone"] = T.groupby(T.ticker.isin(gone)).ret.agg(["count", "mean"]).to_dict()
R["stress"] = summ(pool(commission=0.002, slip_pct=0.002)); R["opt"] = summ(pool(commission=0.0, slip_pct=0.0002))
R["rsi5"] = summ(pool(rsi_entry=5)); R["rsi20"] = summ(pool(rsi_entry=20)); R["notrend"] = summ(pool(trend_len=0)); R["days3"] = summ(pool(exit_mode="days", hold_days=3))
nul = []
for sd in range(5):
    N = pool(random_prob=0.044, seed=sd); nul.append(N)
R["null"] = [summ(x) for x in nul]
yrN = pd.concat([x.groupby("year").ret.mean() for x in nul], axis=1).mean(axis=1)
d = T.groupby("year").ret.mean() - yrN; R["diff_vs_null_t_years"] = d.mean() / (d.std() / np.sqrt(len(d))); R["diff_vs_null_mean"] = d.mean()
def conv(o):
    if isinstance(o, dict): return {str(k): conv(v) for k, v in o.items()}
    if isinstance(o, list): return [conv(v) for v in o]
    if isinstance(o, (float, np.floating)): return round(float(o), 5)
    if isinstance(o, (np.integer,)): return int(o)
    return o
json.dump(conv(R), open("/tmp/bt/mr_results_SP500.json", "w"), indent=1); print(json.dumps(conv(R), indent=1))
