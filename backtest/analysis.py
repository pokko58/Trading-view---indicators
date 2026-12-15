import sys, itertools, json
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bt import *
D = sys.argv[1] if len(sys.argv) > 1 else "data/"  # cartella con DIS.json, SPY.json, URTH.json (Yahoo chart API)
dis = load(D + "DIS.json"); spy = load(D + "SPY.json"); urth = load(D + "URTH.json")
out = {}
def bh(df, start="2010-01-01", end=None):
    s = df["close"][start:end]; return s / s.iloc[0] * 10000
fmt = lambda d: {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in d.items()}

# 1. Base
eq, tr, expo = run(dis)
out["base"] = dict(stats=fmt(stats(eq)), trades=fmt(trade_stats(tr)), exposure=round(expo, 3),
                   reasons=tr.reason.value_counts().to_dict())
end = eq.index[-1]
out["bench"] = {k: fmt(stats(bh(v, end=end))) for k, v in [("DIS", dis), ("SPY", spy)]}
out["bench_urth_2012"] = fmt(stats(bh(urth, "2012-03-01", end)))
out["strat_2012"] = fmt(stats(eq["2012-03-01":]))
# beta/alpha vs SPY
r = eq.pct_change().dropna(); m = spy["close"].pct_change().reindex(r.index).dropna(); r = r.reindex(m.index)
beta = np.cov(r, m)[0, 1] / m.var(); alpha = (r.mean() - beta * m.mean()) * 252
out["base"]["beta_spy"] = round(beta, 3); out["base"]["alpha_ann"] = round(alpha, 4)
# exposure-matched benchmark: SPY scaled by avg notional exposure
avg_notional = (tr.exposure * tr.bars).sum() / max(1, (eq.index.size)) / 10000
out["base"]["avg_notional_frac"] = round(float(avg_notional), 4)

# 2. IS / OOS (parametri fissati a priori, nessuna ottimizzazione)
for name, s, e in [("IS_2010_2018", "2010-01-01", "2018-12-31"), ("OOS_2019_2026", "2019-01-01", None)]:
    eq2, tr2, ex2 = run(dis, start=s, end=e)
    eqs = eq2[s:e]
    out[name] = dict(stats=fmt(stats(eqs)), trades=fmt(trade_stats(tr2)), bh_dis=fmt(stats(bh(dis, s, e))))

# 3. Anno per anno (walk-forward-like: performance per finestra)
yearly = []
for y in range(2010, 2027):
    t = tr[pd.to_datetime(tr.entry_date).dt.year == y]
    e = eq[str(y)]; b = dis["close"][str(y)]
    yearly.append(dict(year=y, n=len(t), strat=round(e.iloc[-1] / e.iloc[0] - 1, 4),
                       dis=round(b.iloc[-1] / b.iloc[0] - 1, 4), spy=round(spy["close"][str(y)].iloc[-1] / spy["close"][str(y)].iloc[0] - 1, 4),
                       sumR=round(t.R.sum(), 2)))
out["yearly"] = yearly

# 4. Robustezza parametri (metrica: R medio per trade, numero trade, CAGR @1%)
grid = []
for re_, am, rr in itertools.product([30, 35, 40, 45, 50], [1.5, 2.0, 2.5, 3.0], [1.5, 2, 3, 4, 5]):
    e, t, _ = run(dis, rsi_entry=re_, atr_mult=am, rr=rr)
    ts = trade_stats(t); st = stats(e)
    grid.append(dict(rsi=re_, atr=am, rr=rr, n=ts["n"], avgR=ts.get("avgR", np.nan), pf=ts.get("pf", np.nan),
                     win=ts.get("win_rate", np.nan), cagr=st["cagr"], mdd=st["mdd"]))
g = pd.DataFrame(grid); g.to_csv("grid_DIS.csv", index=False)
out["grid_summary"] = dict(n_combos=len(g), share_avgR_pos=round((g.avgR > 0).mean(), 3),
                           share_pf_gt_1_2=round((g.pf > 1.2).mean(), 3),
                           median_avgR=round(g.avgR.median(), 3), best=g.sort_values("avgR").iloc[-1].round(3).to_dict(),
                           worst=g.sort_values("avgR").iloc[0].round(3).to_dict(),
                           by_rr=g.groupby("rr").avgR.median().round(3).to_dict(),
                           by_rsi=g.groupby("rsi").avgR.median().round(3).to_dict(),
                           by_atr=g.groupby("atr").avgR.median().round(3).to_dict())
# varianti di regole
variants = {"senza_R4": dict(use_rule4=False), "senza_pendenza": dict(use_slope=False),
            "senza_uscita_trend": dict(exit_below_slow=False), "senza_uscita_tempo": dict(max_bars=0),
            "uscita_RSI75": dict(rsi_exit_on=True), "SMA20/100": dict(sma_fast=20, sma_slow=100)}
out["variants"] = {k: fmt({**trade_stats(run(dis, **v)[1]), "cagr": stats(run(dis, **v)[0])["cagr"]}) for k, v in variants.items()}

# 5. Rischio per trade
risk = {}
for rp in [0.5, 1, 2, 3, 5, 10]:
    e, t, ex = run(dis, risk_pct=rp); s = stats(e)
    risk[rp] = dict(cagr=round(s["cagr"], 4), vol=round(s["vol"], 4), mdd=round(s["mdd"], 4), sharpe=round(s["sharpe"], 3),
                    sortino=round(s["sortino"], 3), exposure=round(ex, 3), avg_pos_frac=round(float((t.exposure / 10000).median()), 3))
out["risk"] = risk

# 6. Costi
costs = {}
for name, cm, sl in [("ottimistico", 0.0, 0.01), ("base", 0.0005, 0.02), ("stress", 0.002, 0.10)]:
    e, t, _ = run(dis, commission=cm, slippage=sl)
    costs[name] = dict(cagr=round(stats(e)["cagr"], 4), avgR=round(t.R.mean(), 3), pf=round(trade_stats(t)["pf"], 3))
out["costs"] = costs

# 7. Test nullo: ingressi casuali con stesse uscite, stesso numero atteso di trade
null = []
for sd in range(500):
    e, t, _ = run(dis, random_entry_prob=0.02, seed=sd)
    if len(t) >= 10: null.append(t.R.mean())
null = np.array(null)
out["null"] = dict(runs=len(null), mean=round(null.mean(), 3), p95=round(np.percentile(null, 95), 3),
                   pct_null_better=round((null >= tr.R.mean()).mean(), 3))

# 8. Monte Carlo sui trade (bootstrap dei rendimenti per trade, sizing 1% e 10%)
rng = np.random.default_rng(42)
R = tr.R.to_numpy(); N = len(R)
mc = {}
for rp in [1, 10]:
    for paths in [1000, 5000, 10000]:
        sims = rng.choice(R, size=(paths, N), replace=True)
        cap = np.cumprod(1 + sims * rp / 100, axis=1)
        final = cap[:, -1]; peak = np.maximum.accumulate(np.concatenate([np.ones((paths, 1)), cap], axis=1), axis=1)[:, 1:]
        mdd = (cap / peak - 1).min(axis=1)
        mc[f"{rp}%_{paths}"] = dict(p_loss=round((final < 1).mean(), 3), p_double=round((final >= 2).mean(), 3),
                                   p_ruin_50=round((cap.min(axis=1) <= 0.5).mean(), 3),
                                   median_final=round(np.median(final), 3), p5_final=round(np.percentile(final, 5), 3),
                                   median_mdd=round(np.median(mdd), 3), p95_worst_mdd=round(np.percentile(mdd, 5), 3))
out["montecarlo"] = mc
# probabilità di 8+ perdite consecutive in 34 trade con win rate osservato
out["base"]["trade_list_R"] = [round(x, 2) for x in R]
json.dump(out, open("results_DIS.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
