import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bt import load
from universe import load_universe
import numpy as np, pandas as pd
def build(members="/tmp/sp/members.csv", px="/tmp/sp/px", spy="/tmp/bt/data/SPY.json", start="2008-01-01"):
    U, rep = load_universe(members, px)
    s = load(spy); cal = s.index[s.index >= start]
    names = list(U); T, K = len(cal), len(names)
    P = {k: np.full((T, K), np.nan, dtype=np.float32) for k in "OHLCV"}; MEM = np.zeros((T, K), bool)
    for j, tk in enumerate(names):
        df, al = U[tk]; pos = cal.get_indexer(df.index); ok = pos >= 0
        for k, col in zip("OHLCV", ["open", "high", "low", "close", "volume"]):
            P[k][pos[ok], j] = df[col].to_numpy()[ok]
        MEM[pos[ok], j] = np.asarray(al)[ok]
    np.savez_compressed("/tmp/sp/panel.npz", cal=cal.values.astype("datetime64[ns]"), names=np.array(names), MEM=MEM, **P)
    return cal, names
if __name__ == "__main__":
    cal, names = build(); print(len(cal), len(names))
