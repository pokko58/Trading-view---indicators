import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sp_portfolio import *
from universe import load_universe
out = {}
names, A, SIG, LASTI, cal = pd.read_pickle("/tmp/sp/prepared.pkl")
spy = load("/tmp/bt/data/SPY.json")
# strategia vs nullo su 20 seed ciascuno (stesso N=10, rischio 1%)
S, Nl = [], []
for sd in range(20):
    e, t = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, seed=sd); S.append((stats(e), t.ret.mean(), len(t)))
    e, t = simulate(cal, A, SIG, LASTI, N=10, risk_pct=1, seed=500 + sd, random_prob=0.004); Nl.append((stats(e), t.ret.mean(), len(t)))
f = lambda L, k: np.array([x[0][k] for x in L])
out["strat20"] = dict(cagr_mean=f(S, "cagr").mean(), cagr_min=f(S, "cagr").min(), cagr_max=f(S, "cagr").max(),
                      sharpe_mean=f(S, "sharpe").mean(), mdd_mean=f(S, "mdd").mean(), ret_per_trade=np.mean([x[1] for x in S]), n=np.mean([x[2] for x in S]))
out["null20"] = dict(cagr_mean=f(Nl, "cagr").mean(), cagr_min=f(Nl, "cagr").min(), cagr_max=f(Nl, "cagr").max(),
                     sharpe_mean=f(Nl, "sharpe").mean(), mdd_mean=f(Nl, "mdd").mean(), ret_per_trade=np.mean([x[1] for x in Nl]), n=np.mean([x[2] for x in Nl]))
out["share_null_cagr_above_strat_mean"] = float((f(Nl, "cagr") >= f(S, "cagr").mean()).mean())
# Monte Carlo: bootstrap a blocchi di 3 mesi dei rendimenti mensili (strategia base vs SPY, stessi blocchi)
e = pd.read_pickle("/tmp/sp/eq_base.pkl"); ms = e.resample("ME").last().pct_change().dropna()
mb = spy.close.resample("ME").last().pct_change().reindex(ms.index).fillna(0)
rng = np.random.default_rng(7); n = len(ms); B = 3; mc = {}
for paths in [1000, 5000, 10000]:
    fin, finb, mdd = [], [], []
    for _ in range(paths):
        starts = rng.integers(0, n - B, size=n // B + 1); idx = np.concatenate([np.arange(s, s + B) for s in starts])[:n]
        r = ms.to_numpy()[idx]; rb = mb.to_numpy()[idx]; cap = np.cumprod(1 + r)
        fin.append(cap[-1]); finb.append(np.prod(1 + rb)); mdd.append((cap / np.maximum.accumulate(cap) - 1).min())
    fin, finb, mdd = map(np.array, (fin, finb, mdd))
    mc[paths] = dict(p_loss=(fin < 1).mean(), p_double=(fin >= 2).mean(), p_halve=(fin <= 0.5).mean(), p_beat_spy=(fin > finb).mean(),
                     median_final=np.median(fin), p5_final=np.percentile(fin, 5), median_mdd=np.median(mdd), p5_mdd=np.percentile(mdd, 5))
out["mc"] = mc
# robustezza parametri (3 seed per combinazione)
U, _ = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
grid = []
for rsi_e in [35, 40, 45]:
    p = {**DEFAULT, "rsi_entry": rsi_e}
    nm, A2, SIG2, L2 = prepare(U, cal, p)
    for am in [1.5, 2.0, 3.0]:
        for rr in [2.0, 3.0, 4.0]:
            pp = {**p, "atr_mult": am, "rr": rr}
            r = [simulate(cal, A2, SIG2, L2, N=10, risk_pct=1, seed=s, p=pp) for s in range(3)]
            grid.append(dict(rsi=rsi_e, atr=am, rr=rr, cagr=np.mean([stats(x[0])["cagr"] for x in r]),
                             sharpe=np.mean([stats(x[0])["sharpe"] for x in r]), mdd=np.mean([stats(x[0])["mdd"] for x in r]),
                             avgR=np.mean([x[1].R.mean() for x in r])))
g = pd.DataFrame(grid); g.to_csv("/tmp/sp/grid_sp.csv", index=False)
out["grid"] = dict(cagr_min=g.cagr.min(), cagr_max=g.cagr.max(), cagr_median=g.cagr.median(), share_cagr_gt_spy=(g.cagr > 0.1336).mean(),
                   sharpe_min=g.sharpe.min(), sharpe_max=g.sharpe.max(), share_sharpe_gt_spy=(g.sharpe > 0.8193).mean(),
                   by_rsi=g.groupby("rsi").cagr.median().to_dict(), by_atr=g.groupby("atr").cagr.median().to_dict(), by_rr=g.groupby("rr").cagr.median().to_dict(),
                   best=g.sort_values("sharpe").iloc[-1].to_dict())
def conv(o):
    if isinstance(o, dict): return {str(k): conv(v) for k, v in o.items()}
    return round(float(o), 4) if isinstance(o, (float, np.floating, np.integer, int)) else o
json.dump(conv(out), open("/tmp/sp/extra_results.json", "w"), indent=1)
print(json.dumps(conv(out), indent=1))
