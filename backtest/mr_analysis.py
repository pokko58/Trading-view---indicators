import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mr import *
D = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bt/data/"
dis = load(D + "DIS.json"); spy = load(D + "SPY.json")
R = {}
def ts(t):
    if len(t) == 0: return dict(n=0)
    w = t[t.ret > 0]; L = t[t.ret <= 0]
    return dict(n=len(t), win=len(w) / len(t), avg_win=w.ret.mean(), avg_loss=L.ret.mean(), exp=t.ret.mean(),
                pf=w.ret.sum() / -L.ret.sum() if len(L) else np.inf, hold=t.bars.mean() + 1,
                worst=t.ret.min(), best=t.ret.max(),
                maxlose=max((len(list(g)) for k, g in itertools.groupby(list(t.ret <= 0)) if k), default=0),
                maxwin=max((len(list(g)) for k, g in itertools.groupby(list(t.ret > 0)) if k), default=0))
def bh(df, s="2010-01-01", e=None): x = df.close[s:e]; return x / x.iloc[0]
e, t, x = run_mr(dis); R["base"] = dict(stats=stats(e), trades=ts(t), exposure=x, why=t.why.value_counts().to_dict())
r = e.pct_change().dropna(); m = spy.close.pct_change().reindex(r.index).fillna(0); b = np.cov(r, m)[0, 1] / m.var()
R["base"]["beta"] = b; R["base"]["alpha"] = (r.mean() - b * m.mean()) * 252
R["bh_dis"] = stats(bh(dis)); R["bh_spy"] = stats(bh(spy))
# drift: rendimento medio di DIS in un periodo di uguale durata, solo nei giorni in trend (close>SMA200)
c = dis.close; sma = c.rolling(200).mean(); fwd = c.shift(-4) / c - 1  # ~4 giorni
R["drift_4d_in_trend"] = float(fwd[(c > sma) & (c.index >= "2010-01-01")].mean())
# periodi
for nm, s, en in [("2000_2009", "2000-01-01", "2009-12-31"), ("IS_2010_2018", "2010-01-01", "2018-12-31"), ("OOS_2019_2026", "2019-01-01", None)]:
    e2, t2, x2 = run_mr(dis, start=s, end=en); R[nm] = dict(stats=stats(e2), trades=ts(t2), exposure=x2, bh=stats(bh(dis, s, en)))
# nullo
nul = []
freq = len(t) / max(1, ((dis.close > dis.close.rolling(200).mean()) & (dis.index >= "2010-01-01")).sum())
for sd in range(1000):
    e3, t3, _ = run_mr(dis, random_prob=freq * 1.0, seed=sd)
    nul.append((t3.ret.mean() if len(t3) else np.nan, stats(e3)["cagr"], len(t3)))
nul = np.array(nul)
R["null"] = dict(freq=freq, exp_mean=np.nanmean(nul[:, 0]), exp_p95=np.nanpercentile(nul[:, 0], 95), cagr_mean=np.nanmean(nul[:, 1]),
                 n_mean=nul[:, 2].mean(), share_exp_ge=float(np.mean(nul[:, 0] >= t.ret.mean())), share_cagr_ge=float(np.mean(nul[:, 1] >= stats(e)["cagr"])))
# griglia
G = []
for thr, ex, tl in itertools.product([2, 5, 10, 15, 20, 25], ["sma", "rsi", "days3", "days5"], [200, 100, 0]):
    kw = dict(rsi_entry=thr, trend_len=tl)
    if ex.startswith("days"): kw.update(exit_mode="days", hold_days=int(ex[4:]))
    else: kw.update(exit_mode=ex)
    e4, t4, x4 = run_mr(dis, **kw); s4 = stats(e4); q = ts(t4)
    G.append(dict(rsi=thr, exit=ex, trend=tl, n=q["n"], win=q.get("win"), exp=q.get("exp"), pf=q.get("pf"), cagr=s4["cagr"], sharpe=s4["sharpe"], mdd=s4["mdd"], expo=x4))
g = pd.DataFrame(G); g.to_csv("/tmp/bt/mr_grid_DIS.csv", index=False)
R["grid"] = dict(n=len(g), share_exp_pos=float((g.exp > 0).mean()), share_pf_gt_12=float((g.pf > 1.2).mean()),
                 by_rsi=g.groupby("rsi").exp.median().to_dict(), by_exit=g.groupby("exit").exp.median().to_dict(), by_trend=g.groupby("trend").exp.median().to_dict(),
                 best_sharpe=g.sort_values("sharpe").iloc[-1].to_dict(), max_cagr=float(g.cagr.max()))
# stop e costi
R["stops"] = {str(sp): dict(**{k: v for k, v in ts(run_mr(dis, stop_pct=sp)[1]).items() if k in ["n", "win", "exp", "pf", "worst"]}, cagr=stats(run_mr(dis, stop_pct=sp)[0])["cagr"]) for sp in [None, 3, 5, 10]}
R["costs"] = {nm: dict(exp=run_mr(dis, commission=cm, slip_pct=sl)[1].ret.mean(), cagr=stats(run_mr(dis, commission=cm, slip_pct=sl)[0])["cagr"])
              for nm, cm, sl in [("ottimistico", 0, 0.0002), ("base", 0.0005, 0.0005), ("stress", 0.002, 0.002)]}
# Monte Carlo (capitale intero per trade)
rng = np.random.default_rng(1); rets = t.ret.to_numpy(); mc = {}
for paths in [1000, 5000, 10000]:
    S = rng.choice(rets, size=(paths, len(rets))); cap = np.cumprod(1 + S, axis=1); pk = np.maximum.accumulate(np.hstack([np.ones((paths, 1)), cap]), axis=1)[:, 1:]
    mdd = (cap / pk - 1).min(1); fin = cap[:, -1]
    mc[paths] = dict(p_loss=(fin < 1).mean(), p_double=(fin >= 2).mean(), p_halve=(cap.min(1) <= .5).mean(), med=np.median(fin), p5=np.percentile(fin, 5), mdd_med=np.median(mdd), mdd_p5=np.percentile(mdd, 5))
R["mc"] = mc
def conv(o):
    if isinstance(o, dict): return {str(k): conv(v) for k, v in o.items()}
    if isinstance(o, (float, np.floating)): return round(float(o), 5)
    if isinstance(o, (np.integer,)): return int(o)
    return o
json.dump(conv(R), open("/tmp/bt/mr_results_DIS.json", "w"), indent=1)
print(json.dumps(conv(R), indent=1))
