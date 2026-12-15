"""Backtest Python della strategia Pine 'SMA + RSI Pullback - Long Only'.
Replica le regole del file strategies/sma_rsi_pullback_long.pine.
Esecuzione: segnale a chiusura barra t, ordine all'apertura t+1.
Stop/target fissi calcolati sul close del segnale, attivi dalla barra di ingresso.
Se stop e target sono toccati nella stessa barra si assume lo STOP (ipotesi prudente).
Se l'apertura salta oltre lo stop/target, l'esecuzione avviene all'apertura.
Prezzi OHLC aggiustati per split e dividendi (fattore adjclose/close)."""
import json, sys, math
import numpy as np, pandas as pd

def load(path):
    r = json.load(open(path))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]; adj = r["indicators"]["adjclose"][0]["adjclose"]
    df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
                       "volume": q["volume"], "adj": adj},
                      index=pd.to_datetime(r["timestamp"], unit="s").normalize())
    df = df.dropna()
    df = df[~df.index.duplicated(keep="last")]
    f = df["adj"] / df["close"]
    for c in ["open", "high", "low", "close"]:
        df[c] = df[c] * f
    return df[["open", "high", "low", "close", "volume"]]

def rsi_wilder(c, n):
    d = c.diff(); up = d.clip(lower=0); dn = -d.clip(upper=0)
    au = up.ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + au / ad)

def atr_wilder(df, n):
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False, min_periods=n).mean()

DEFAULT = dict(sma_fast=50, sma_slow=200, use_slope=True, slope_look=20, rsi_len=14, rsi_entry=40.0,
               use_rule4=True, rsi_exit_on=False, rsi_exit=75.0, atr_len=14, atr_mult=2.0, rr=3.0,
               exit_below_slow=True, max_bars=60, risk_pct=1.0, max_pos_pct=100.0,
               commission=0.0005, slippage=0.02, capital=10000.0,
               start="2010-01-01", end=None, random_entry_prob=None, seed=0, allowed=None, slip_pct=None)

def run(df, **kw):
    p = {**DEFAULT, **kw}
    o, h, l, c = (df[k].to_numpy() for k in ["open", "high", "low", "close"])
    sf = df["close"].rolling(p["sma_fast"]).mean().to_numpy()
    ss = df["close"].rolling(p["sma_slow"]).mean().to_numpy()
    rsi = rsi_wilder(df["close"], p["rsi_len"]).to_numpy()
    atr = atr_wilder(df, p["atr_len"]).to_numpy()
    idx = df.index
    start = pd.Timestamp(p["start"]); end = pd.Timestamp(p["end"]) if p["end"] else idx[-1]
    inwin = (idx >= start) & (idx <= end)
    sigok = inwin if p["allowed"] is None else (inwin & np.asarray(p["allowed"]))
    rng = np.random.default_rng(p["seed"])
    n = len(df); cash = p["capital"]; qty = 0.0
    equity = np.full(n, np.nan); trades = []
    pending_entry = None; pending_close = None; pos = None
    com = p["commission"]
    slipf = (lambda px: px * p["slip_pct"]) if p["slip_pct"] is not None else (lambda px: p["slippage"])
    for t in range(n):
        # 1) ordini in sospeso eseguiti all'apertura della barra t
        if pending_close is not None and pos is not None:
            px = o[t] - slipf(o[t])
            cash += qty * px * (1 - com)
            pos.update(exit_date=idx[t], exit_px=px, reason=pending_close, exit_i=t); trades.append(pos)
            pos = None; qty = 0.0; pending_close = None
        if pending_entry is not None:
            q, stop, tgt, sig_i = pending_entry; pending_entry = None
            px = o[t] + slipf(o[t])
            cost = q * px * (1 + com)
            if cost > cash:  # gap: riduci la quantità per non usare leva
                q = math.floor(cash / (px * (1 + com))); cost = q * px * (1 + com)
            if q > 0:
                cash -= cost; qty = q
                pos = dict(entry_date=idx[t], entry_px=px, qty=q, stop=stop, tgt=tgt, risk=(c[sig_i] - stop), entry_i=t)
        # 2) stop / target intrabar
        if pos is not None:
            exit_px = None; reason = None
            if o[t] <= pos["stop"]:
                exit_px, reason = o[t], "Stop (gap)"
            elif o[t] >= pos["tgt"]:
                exit_px, reason = o[t], "Target (gap)"
            elif l[t] <= pos["stop"]:
                exit_px, reason = pos["stop"], "Stop"
            elif h[t] >= pos["tgt"]:
                exit_px, reason = pos["tgt"], "Target"
            if exit_px is not None:
                px = exit_px - slipf(exit_px) if "Stop" in reason else exit_px
                cash += qty * px * (1 - com)
                pos.update(exit_date=idx[t], exit_px=px, reason=reason, exit_i=t); trades.append(pos)
                pos = None; qty = 0.0
        # 3) logica a chiusura di barra
        eq = cash + qty * c[t]; equity[t] = eq
        if pos is not None:
            if p["exit_below_slow"] and c[t] < ss[t]:
                pending_close = "Trend rotto"
            elif p["rsi_exit_on"] and rsi[t] > p["rsi_exit"]:
                pending_close = "RSI alto"
            elif p["max_bars"] > 0 and (t - pos["entry_i"]) >= p["max_bars"]:
                pending_close = "Tempo"
        elif pending_entry is None and sigok[t] and t > 0 and not np.isnan(ss[t]) and not np.isnan(atr[t]):
            if p["random_entry_prob"] is not None:
                sig = rng.random() < p["random_entry_prob"]
            else:
                r1 = c[t] > ss[t]
                r2 = sf[t] > ss[t] and (not p["use_slope"] or (t >= p["slope_look"] and ss[t] > ss[t - p["slope_look"]]))
                r3 = rsi[t - 1] <= p["rsi_entry"] < rsi[t]
                r4 = (not p["use_rule4"]) or c[t] > o[t]
                sig = r1 and r2 and r3 and r4
            if sig and t + 1 < n:
                stop = c[t] - p["atr_mult"] * atr[t]; rpu = c[t] - stop
                if rpu > 0:
                    q = math.floor(min(eq * p["risk_pct"] / 100 / rpu, eq * p["max_pos_pct"] / 100 / c[t]))
                    if q > 0:
                        pending_entry = (q, stop, c[t] + p["rr"] * rpu, t)
    # chiudi eventuale posizione aperta all'ultimo close (mark-to-market)
    if pos is not None:
        pos.update(exit_date=idx[-1], exit_px=c[-1], reason="Aperta", exit_i=n - 1); trades.append(pos)
    eq = pd.Series(equity, index=idx)[inwin]
    tr = pd.DataFrame(trades)
    if len(tr):
        tr["pnl"] = tr["qty"] * (tr["exit_px"] * (1 - com) - tr["entry_px"] * (1 + com))
        tr["ret"] = tr["exit_px"] * (1 - com) / (tr["entry_px"] * (1 + com)) - 1
        tr["R"] = (tr["exit_px"] - tr["entry_px"]) / tr["risk"]
        tr["bars"] = tr["exit_i"] - tr["entry_i"]
        tr["exposure"] = tr["qty"] * tr["entry_px"]
    # esposizione giornaliera
    inpos = np.zeros(n, bool)
    for _, r in tr.iterrows():
        inpos[int(r.entry_i):int(r.exit_i) + 1] = True
    return eq, tr, pd.Series(inpos, index=idx)[inwin].mean()

def stats(eq, rf=0.0):
    eq = eq.dropna(); r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    vol = r.std() * np.sqrt(252)
    sharpe = (r.mean() * 252 - rf) / vol if vol > 0 else np.nan
    dn = r[r < 0].std() * np.sqrt(252)
    sortino = (r.mean() * 252 - rf) / dn if dn > 0 else np.nan
    dd = eq / eq.cummax() - 1; mdd = dd.min()
    yearly = eq.resample("YE").last().pct_change()
    yearly.iloc[0] = eq.resample("YE").last().iloc[0] / eq.iloc[0] - 1
    return dict(total=eq.iloc[-1] / eq.iloc[0] - 1, cagr=cagr, vol=vol, sharpe=sharpe, sortino=sortino,
                mdd=mdd, calmar=cagr / abs(mdd) if mdd < 0 else np.nan,
                best_year=yearly.max(), worst_year=yearly.min())

def trade_stats(tr):
    if len(tr) == 0: return dict(n=0)
    w = tr[tr.pnl > 0]; L = tr[tr.pnl <= 0]
    streak = lambda s: max((len(list(g)) for k, g in __import__("itertools").groupby(s) if k), default=0)
    return dict(n=len(tr), win_rate=len(w) / len(tr), avg_win=w.ret.mean() if len(w) else 0,
                avg_loss=L.ret.mean() if len(L) else 0, avgR=tr.R.mean(),
                pf=w.pnl.sum() / -L.pnl.sum() if len(L) and L.pnl.sum() < 0 else np.inf,
                expectancy=tr.ret.mean(), hold=tr.bars.mean(),
                max_win_streak=streak(list(tr.pnl > 0)), max_loss_streak=streak(list(tr.pnl <= 0)))
