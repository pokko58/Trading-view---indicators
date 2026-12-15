import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sp_portfolio import *
names, A, SIG, LASTI, cal = pd.read_pickle("/tmp/sp/prepared.pkl")
spy = load("/tmp/bt/data/SPY.json"); urth = load("/tmp/bt/data/URTH.json")
res = {}
def summ(eq, tr):
    s = stats(eq); r = eq.pct_change().dropna(); m = spy.close.pct_change().reindex(r.index).fillna(0)
    beta = np.cov(r, m)[0, 1] / m.var(); s["beta"] = beta; s["alpha"] = (r.mean() - beta * m.mean()) * 252
    if len(tr):
        w = tr[tr.ret > 0]; L = tr[tr.ret <= 0]
        s.update(n=len(tr), win=len(w) / len(tr), avgR=tr.R.mean(), pf=w.ret.sum() / -L.ret.sum(),
                 hold=(tr.exit_t - tr.entry_t).mean(), avg_win=w.ret.mean(), avg_loss=L.ret.mean(),
                 trades_per_year=len(tr) / ((eq.index[-1] - eq.index[0]).days / 365.25))
        lose = (tr.sort_values("exit_t").ret <= 0).astype(int).to_numpy()
        s["max_loss_streak"] = max((len(list(g)) for k, g in itertools.groupby(lose) if k), default=0)
    return {k: round(float(v), 4) for k, v in s.items()}
import itertools
t0 = time.time()
for N in [5, 10, 20]:
    for rp in [0.5, 1, 2]:
        eq, tr = simulate(cal, A, SIG, LASTI, N=N, risk_pct=rp)
        res[f"N{N}_r{rp}"] = summ(eq, tr)
        if N == 10 and rp == 1: eq.to_pickle("/tmp/sp/eq_base.pkl"); tr.to_pickle("/tmp/sp/tr_base.pkl")
print("grid", round(time.time() - t0)); 
for sd in range(1, 6):
    eq, tr = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, seed=sd); res[f"N10_r1_seed{sd}"] = summ(eq, tr)
for name, s, e in [("IS", "2010-01-01", "2018-12-31"), ("OOS", "2019-01-01", None)]:
    eq, tr = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, start=s, end=e); res[f"{name}_strat"] = summ(eq, tr)
    b = spy.close[s:e]; res[f"{name}_spy"] = {k: round(float(v), 4) for k, v in stats(b / b.iloc[0] * 1e4).items()}
for name, cm, sl in [("cost_opt", 0.0, 0.0002), ("cost_stress", 0.002, 0.002)]:
    eq, tr = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, commission=cm, slip=sl); res[name] = summ(eq, tr)
nul = []
for sd in range(20):
    eq, tr = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, seed=100 + sd, random_prob=0.004); nul.append(summ(eq, tr))
res["null"] = nul
e = pd.read_pickle("/tmp/sp/eq_base.pkl")
b = spy.close[e.index[0]:e.index[-1]]; res["spy"] = {k: round(float(v), 4) for k, v in stats(b / b.iloc[0] * 1e4).items()}
u = urth.close["2012-03-01":e.index[-1]]; res["urth_2012"] = {k: round(float(v), 4) for k, v in stats(u / u.iloc[0] * 1e4).items()}
res["strat_2012"] = {k: round(float(v), 4) for k, v in stats(e["2012-03-01":]).items()}
json.dump(res, open("/tmp/sp/portfolio_results.json", "w"), indent=1)
print("done", round(time.time() - t0))
