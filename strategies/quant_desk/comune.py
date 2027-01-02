"""Dati, simulatore veloce (stesse regole del modo 'hold' di Vibe-Trading) e ponte verso il motore di Vibe-Trading."""
import json, sys, tempfile, pathlib, numpy as np, pandas as pd
from numba import njit
Z = np.load("dati.npz"); cal = pd.DatetimeIndex(Z["cal"]); nomi = [str(x) for x in Z["nomi"]]; P = Z["P"]; M = Z["M"]; O, H, L, C, V, D = [P[:, :, i].copy() for i in range(6)]
SPY = pd.Series(Z["spy"][:, 3], cal); T, K = C.shape
irx = json.load(open("px/^IRX.json"))["chart"]["result"][0]
RF = pd.Series(irx["indicators"]["quote"][0]["close"], pd.to_datetime(irx["timestamp"], unit="s").normalize(), dtype=float).dropna(); RF = RF[~RF.index.duplicated()].reindex(cal).ffill().fillna(0) / 100 / 252
i = lambda d: int(cal.searchsorted(pd.Timestamp(d)))
a0, aM, aIS = i("2000-01-01"), i("2010-01-01"), i("2019-01-01")

@njit
def simula(W, O, C, a, b, cap, slip, minimo):
    """W[t]=peso deciso alla chiusura t, eseguito all'apertura t+1; tra ingresso e uscita il peso non si ritocca."""
    K = W.shape[1]; cash = cap; q = np.zeros(K); ep = np.zeros(K); cost = np.zeros(K); lc = np.zeros(K); eq = np.zeros(b - a); inn = np.zeros(b - a); tr = []; gi = np.zeros(K, np.int64)
    for t in range(a, b):
        w = W[t - 1] if t > a else W[t - 1] * 0
        E = cash
        for j in range(K):
            if q[j] > 0: E += q[j] * (O[t, j] if O[t, j] == O[t, j] else lc[j])
        for j in range(K):
            if q[j] > 0 and w[j] <= 1e-9 and O[t, j] == O[t, j]:
                v = q[j] * O[t, j] * (1 - slip) - minimo; cash += v; tr.append((gi[j], t, j, v - cost[j], v / cost[j] - 1)); q[j] = 0
        s = w.sum(); s = max(s, 1.0); tot = 0.0; n = 0
        for j in range(K):
            if w[j] > 1e-9 and q[j] == 0 and O[t, j] == O[t, j]: tot += w[j] / s * E; n += 1
        f = min(1.0, max(0.0, (cash - n * minimo) / tot)) if tot > 0 else 0.0
        for j in range(K):
            if w[j] > 1e-9 and q[j] == 0 and O[t, j] == O[t, j] and f > .05:
                x = w[j] / s * E * f; p = O[t, j] * (1 + slip); q[j] = np.floor(x / p * 100) / 100
                if q[j] <= 0: q[j] = 0; continue
                cost[j] = q[j] * p + minimo; cash -= cost[j]; ep[j] = p; gi[j] = t; lc[j] = O[t, j]
        E = cash; v = 0.0
        for j in range(K):
            if q[j] > 0:
                if C[t, j] == C[t, j]: lc[j] = C[t, j]
                v += q[j] * lc[j]
        eq[t - a] = E + v; inn[t - a] = v / (E + v)
    return eq, inn, tr

def metr(eq, a, b, base=None):
    idx = cal[a:b]; e = pd.Series(eq, idx); r = e.pct_change().dropna(); x = r - RF.reindex(r.index); y = (idx[-1] - idx[0]).days / 365.25
    an = e.resample("YE").last(); an = an / an.shift().fillna(e.iloc[0]) - 1; cg = (e.iloc[-1] / (base or e.iloc[0])) ** (1 / y) - 1; dd = (e / e.cummax() - 1).min()
    b_ = (SPY.pct_change() - RF).reindex(r.index); be = x.cov(b_) / b_.var(); al = x.mean() - be * b_.mean(); res = x - al - be * b_
    return dict(cagr=cg, vol=r.std() * 252**.5, sharpe=x.mean() / x.std() * 252**.5, sortino=x.mean() / np.sqrt((np.minimum(x, 0)**2).mean()) * 252**.5, mdd=dd, calmar=-cg / dd, beta=be, alpha=al * 252, t_alpha=al / (res.std() / len(x)**.5), anno_max=an.max(), anno_min=an.min())

def vibe(W, a, b, cap, slip, minimo, validazione=True):
    """Fa eseguire gli stessi pesi al motore azioni USA di Vibe-Trading."""
    from backtest.engines.global_equity import GlobalEquityEngine
    col = np.flatnonzero((W[a:b - 1] > 0).any(0)); idx = cal[a:b]; cod = {j: nomi[j] + ".US" for j in col}; dm, sg = {}, {}
    for j in col:
        ok = ~np.isnan(C[a:b, j]); ix = idx[ok]; dm[cod[j]] = pd.DataFrame(dict(open=O[a:b, j][ok], high=H[a:b, j][ok], low=L[a:b, j][ok], close=C[a:b, j][ok], volume=V[a:b, j][ok]), ix); sg[cod[j]] = pd.Series(W[a:b, j][ok], ix)
    class Carica:
        name = "local"
        def fetch(self, *x, **k): return {c: d.copy() for c, d in dm.items()}
    class Pesi:
        def generate(self, _): return sg
    cfg = dict(source="local", codes=list(dm), start_date=str(idx[0])[:10], end_date=str(idx[-1])[:10], interval="1D", initial_cash=cap, engine="daily", position_adjustment="hold", slippage_us=slip)
    if minimo: cfg.update(commission_per_share=0.0, commission_min=minimo)
    if validazione: cfg["validation"] = dict(monte_carlo=dict(n_simulations=1000), bootstrap=dict(n_bootstrap=1000), walk_forward=dict(n_windows=5))
    run = pathlib.Path(tempfile.mkdtemp(prefix="vibe_")); e = GlobalEquityEngine(cfg, "us"); m = e.run_backtest(cfg, Carica(), Pesi(), run, emit_metrics=False)
    eq = pd.Series([s.equity for s in e.equity_snapshots], [s.timestamp for s in e.equity_snapshots]).reindex(idx).ffill().fillna(cap)
    return m, eq.to_numpy(), e.trades, run
