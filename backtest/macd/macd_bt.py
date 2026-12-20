"""Backtest Python di strategies/macd_luca_long_short_daily.pine (grafico daily).
Semantica replicata da TradingView:
- segnale a chiusura della barra t (MACD-signal incrocia 0, filtro RSI, filtro SMA, nessuna posizione aperta)
- ingresso a mercato all'apertura di t+1, quantità = 100% equity / close del segnale
- strategy.exit viene emesso alla chiusura della barra in cui la posizione esiste: stop/TP sono attivi
  dalla barra successiva all'ingresso e ricalcolati ogni giorno con l'ATR corrente (prezzo medio +/- k*ATR_t)
- gap oltre stop/TP: esecuzione all'apertura; stop e TP nella stessa barra: regola TradingView
  (se l'apertura è più vicina al massimo, il prezzo va prima al massimo e poi al minimo, altrimenti il contrario)
- nessuna uscita su segnale opposto: si esce solo con stop o target (come nello script)
Costi: commissione % per lato, slippage % sugli ordini a mercato e stop, costo di prestito annuo sugli short."""
import sys, os, math, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from bt import load, rsi_wilder, atr_wilder, stats, trade_stats

P0 = dict(fast=12, slow=26, sig=9, rsi_len=14, rsi_long=50.0, rsi_short=50.0, sma=200, atr_len=14,
          k_sl=2.0, k_tp=4.0, sides="LS", commission=0.0, slip=0.0, borrow=0.0, capital=10000.0,
          start="2000-01-01", end=None, rand=None, seed=0, stop_first=False, use_rsi=True, use_sma=True)
COSTS = dict(zero=dict(commission=0.0, slip=0.0, borrow=0.0),
             base=dict(commission=0.0005, slip=0.0005, borrow=0.005),
             stress=dict(commission=0.001, slip=0.0015, borrow=0.02))

def indicators(df, p):
    c = df.close
    m = c.ewm(span=p["fast"], adjust=False).mean() - c.ewm(span=p["slow"], adjust=False).mean()
    d = m - m.ewm(span=p["sig"], adjust=False).mean()
    return d.to_numpy(), rsi_wilder(c, p["rsi_len"]).to_numpy(), c.rolling(p["sma"]).mean().to_numpy(), atr_wilder(df, p["atr_len"]).to_numpy()

def signals(df, p, allowed=None):
    d, r, s, a = indicators(df, p); c = df.close.to_numpy()
    up = np.r_[False, (d[1:] > 0) & (d[:-1] <= 0)]; dn = np.r_[False, (d[1:] < 0) & (d[:-1] >= 0)]
    ok = ~np.isnan(s) & ~np.isnan(a) & ~np.isnan(r)
    tl = (c > s) if p["use_sma"] else np.ones_like(ok); ts = (c < s) if p["use_sma"] else np.ones_like(ok)
    rl = (r < p["rsi_long"]) if p["use_rsi"] else np.ones_like(ok); rs = (r > p["rsi_short"]) if p["use_rsi"] else np.ones_like(ok)
    L = up & rl & tl & ok; S = dn & rs & ts & ok
    if "L" not in p["sides"]: L[:] = False
    if "S" not in p["sides"]: S[:] = False
    if allowed is not None: L &= allowed; S &= allowed
    return L, S, tl & ok, ts & ok, a

def run(df, allowed=None, **kw):
    p = {**P0, **kw}
    L, S, eligL, eligS, atr = signals(df, p, allowed)
    if p["rand"] is not None:  # ingressi casuali con stessa frequenza e stesso filtro di trend
        rng = np.random.default_rng(p["seed"])
        L = eligL & (rng.random(len(df)) < p["rand"][0]) if "L" in p["sides"] else L & False
        S = eligS & (rng.random(len(df)) < p["rand"][1]) if "S" in p["sides"] else S & False
        if allowed is not None: L &= allowed; S &= allowed
    o, h, l, c = (df[k].to_numpy() for k in ["open", "high", "low", "close"]); idx = df.index; n = len(df)
    t0 = idx.searchsorted(pd.Timestamp(p["start"])); t1 = n - 1 if p["end"] is None else idx.searchsorted(pd.Timestamp(p["end"]), "right") - 1
    com, slip, bor = p["commission"], p["slip"], p["borrow"] / 252
    cash = p["capital"]; q = 0.0; pos = None; pend = None; eq = np.full(n, np.nan); trades = []
    def close(t, px, why):
        nonlocal cash, q, pos
        cash += q * px - abs(q) * px * com
        sgn = np.sign(q); pos.update(exit_i=t, exit_px=px, why=why)
        pos["ret"] = sgn * (px - pos["epx"]) / pos["epx"] - 2 * com - pos["borrow_paid"] / (abs(q) * pos["epx"])
        pos["R"] = sgn * (px - pos["epx"]) / pos["risk0"]
        trades.append(pos); pos = None; q = 0.0
    for t in range(t0, t1 + 1):
        if pend is not None:  # ingresso all'apertura
            side, qty, risk0 = pend; pend = None
            px = o[t] * (1 + side * slip); q = side * qty
            cash -= q * px + abs(q) * px * com
            pos = dict(side=side, entry_i=t, epx=px, risk0=risk0 * qty / qty, borrow_paid=0.0, armed=None)
        elif pos is not None and pos["armed"] is not None:  # stop/TP emessi alla chiusura precedente
            sl, tp = pos["armed"]; side = pos["side"]
            if side > 0:
                if o[t] <= sl: close(t, o[t] * (1 - slip), "stop gap")
                elif o[t] >= tp: close(t, o[t], "target gap")
                else:
                    hs, ht = l[t] <= sl, h[t] >= tp
                    if hs and ht:
                        high_first = (h[t] - o[t]) < (o[t] - l[t]) and not p["stop_first"]
                        close(t, tp, "target") if high_first else close(t, sl * (1 - slip), "stop")
                    elif hs: close(t, sl * (1 - slip), "stop")
                    elif ht: close(t, tp, "target")
            else:
                if o[t] >= sl: close(t, o[t] * (1 + slip), "stop gap")
                elif o[t] <= tp: close(t, o[t], "target gap")
                else:
                    hs, ht = h[t] >= sl, l[t] <= tp
                    if hs and ht:
                        low_first = (o[t] - l[t]) < (h[t] - o[t]) and not p["stop_first"]
                        close(t, tp, "target") if low_first else close(t, sl * (1 + slip), "stop")
                    elif hs: close(t, sl * (1 + slip), "stop")
                    elif ht: close(t, tp, "target")
        if pos is not None and q < 0:
            b = abs(q) * c[t] * bor; cash -= b; pos["borrow_paid"] += b
        eq[t] = cash + q * c[t]
        if pos is not None:  # strategy.exit ricalcolato con ATR corrente
            s = pos["side"]; pos["armed"] = (pos["epx"] - s * p["k_sl"] * atr[t], pos["epx"] + s * p["k_tp"] * atr[t])
        elif pend is None and t < t1:
            side = 1 if L[t] else (-1 if S[t] else 0)
            if side: pend = (side, eq[t] / c[t], p["k_sl"] * atr[t])
    if pos is not None: close(t1, c[t1], "fine test")
    E = pd.Series(eq, index=idx).iloc[t0:t1 + 1]
    tr = pd.DataFrame(trades)
    if len(tr):
        tr["entry"] = idx[tr.entry_i]; tr["exit"] = idx[tr.exit_i]; tr["bars"] = tr.exit_i - tr.entry_i
        tr["pnl"] = tr.ret
    return E, tr

def tstats(tr):
    if len(tr) == 0: return dict(n=0)
    w = tr[tr.ret > 0]; L = tr[tr.ret <= 0]
    import itertools
    st = lambda s: max((len(list(g)) for k, g in itertools.groupby(s) if k), default=0)
    return dict(n=len(tr), win=len(w) / len(tr), avg_win=w.ret.mean() if len(w) else 0, avg_loss=L.ret.mean() if len(L) else 0,
                exp=tr.ret.mean(), pf=w.ret.sum() / -L.ret.sum() if L.ret.sum() < 0 else np.inf, avgR=tr.R.mean(),
                hold=tr.bars.mean(), win_streak=st(list(tr.ret > 0)), loss_streak=st(list(tr.ret <= 0)))

def full(E, bench_close, tr=None):
    s = stats(E); r = E.pct_change().dropna(); m = bench_close.pct_change().reindex(r.index).fillna(0)
    b = np.cov(r, m)[0, 1] / m.var(); s["beta"] = b; s["alpha"] = (r.mean() - b * m.mean()) * 252
    if tr is not None: s.update(tstats(tr))
    return {k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for k, v in s.items()}
