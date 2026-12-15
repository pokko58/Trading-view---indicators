import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from bt import load, stats
def panel():
    z = np.load("/tmp/sp/panel.npz", allow_pickle=False)
    cal = pd.DatetimeIndex(z["cal"]); return cal, list(z["names"]), z["MEM"], {k: z[k].astype(np.float64) for k in "OHLCV"}
def full_stats(eq, spy_close):
    s = stats(eq); r = eq.pct_change().dropna(); m = spy_close.pct_change().reindex(r.index).fillna(0)
    b = np.cov(r, m)[0, 1] / m.var(); s["beta"] = b; s["alpha"] = (r.mean() - b * m.mean()) * 252
    return {k: float(v) for k, v in s.items()}
def bh(close, s, e=None):
    x = close[s:e]; return x / x.iloc[0]
