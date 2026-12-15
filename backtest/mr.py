"""Mean reversion di breve RSI(2) - solo long.
Segnale a chiusura t, esecuzione all'apertura t+1 (anche le uscite). Prezzi aggiustati split+dividendi.
Regole base: close > SMA(trend) e RSI(2) < soglia -> compra. Esci quando close > SMA(5) (o RSI(2) > X, o dopo N giorni).
Stop di emergenza opzionale (% sotto il prezzo di ingresso, intrabar)."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bt import load, rsi_wilder, stats, trade_stats
import numpy as np, pandas as pd

MR = dict(trend_len=200, rsi_len=2, rsi_entry=10.0, exit_mode="sma", exit_sma=5, exit_rsi=70.0, hold_days=5,
          max_bars=10, stop_pct=None, commission=0.0005, slip_pct=0.0005, capital=10000.0, pos_pct=100.0,
          start="2010-01-01", end=None, allowed=None, random_prob=None, seed=0)

def indicators(df, p):
    c = df.close
    return dict(trend=c.rolling(p["trend_len"]).mean().to_numpy() if p["trend_len"] else np.full(len(df), -np.inf),
                rsi=rsi_wilder(c, p["rsi_len"]).to_numpy(), xsma=c.rolling(p["exit_sma"]).mean().to_numpy())

def run_mr(df, **kw):
    p = {**MR, **kw}; I = indicators(df, p)
    o, h, l, c = (df[k].to_numpy() for k in ["open", "high", "low", "close"])
    idx = df.index; n = len(df)
    st = pd.Timestamp(p["start"]); en = pd.Timestamp(p["end"]) if p["end"] else idx[-1]
    ok = (idx >= st) & (idx <= en)
    if p["allowed"] is not None: ok &= np.asarray(p["allowed"])
    rng = np.random.default_rng(p["seed"]); com, sp = p["commission"], p["slip_pct"]
    cash = p["capital"]; q = 0; pos = None; pend_in = False; pend_out = None
    eq = np.full(n, np.nan); trades = []
    def close(t, px, why):
        nonlocal cash, q, pos
        cash += q * px * (1 - com); pos.update(exit_i=t, exit_px=px, why=why); trades.append(pos); pos = None; q = 0
    for t in range(n):
        if pend_out and pos is not None:
            close(t, o[t] * (1 - sp), pend_out); pend_out = None
        if pend_in:
            pend_in = False; px = o[t] * (1 + sp)
            qq = math.floor(cash * p["pos_pct"] / 100 / (px * (1 + com)))
            if qq > 0:
                cash -= qq * px * (1 + com); q = qq; pos = dict(entry_i=t, entry_px=px, entry_date=idx[t])
        if pos is not None and p["stop_pct"]:
            sl = pos["entry_px"] * (1 - p["stop_pct"] / 100)
            if o[t] <= sl: close(t, o[t] * (1 - sp), "Stop (gap)")
            elif l[t] <= sl: close(t, sl * (1 - sp), "Stop")
        eq[t] = cash + q * c[t]
        if pos is not None:
            held = t - pos["entry_i"]
            if p["exit_mode"] == "sma" and c[t] > I["xsma"][t]: pend_out = "Close > SMA5"
            elif p["exit_mode"] == "rsi" and I["rsi"][t] > p["exit_rsi"]: pend_out = "RSI alto"
            elif p["exit_mode"] == "days" and held + 1 >= p["hold_days"]: pend_out = "Giorni"
            elif p["max_bars"] and held + 1 >= p["max_bars"]: pend_out = "Tempo"
        elif ok[t] and t + 1 < n and not np.isnan(I["rsi"][t]) and c[t] > I["trend"][t]:
            if p["random_prob"] is not None: sig = rng.random() < p["random_prob"]
            else: sig = I["rsi"][t] < p["rsi_entry"]
            if sig: pend_in = True
    if pos is not None: close(n - 1, c[-1], "Aperta")
    eqs = pd.Series(eq, index=idx)[ok if p["allowed"] is None else ((idx >= st) & (idx <= en))]
    tr = pd.DataFrame(trades)
    if len(tr):
        tr["ret"] = tr.exit_px * (1 - com) / (tr.entry_px * (1 + com)) - 1
        tr["pnl"] = tr["ret"]; tr["bars"] = tr.exit_i - tr.entry_i
        tr["R"] = tr["ret"]  # nessuno stop fisso: R non definito, uso il rendimento
    expo = tr.bars.add(1).sum() / max(1, len(eqs)) if len(tr) else 0
    return eqs, tr, expo
