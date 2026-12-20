"""Monte Carlo a blocchi (20 giorni) sui rendimenti giornalieri del portafoglio long-only N=10 (costi base, 2001-2026),
accoppiati a SPY negli stessi giorni. 10.000 percorsi di 10 anni partendo da 10.000 EUR."""
import pickle, json, numpy as np, pandas as pd, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from bt import load
keep = pickle.load(open("/tmp/sp/macd_port_keep.pkl", "rb")); spy = load("/tmp/bt/data/SPY.json")
out = {}
for tag in ["N10_L_base", "N10_LS_base"]:
    E = keep[tag][0]; r = E.pct_change().dropna(); m = spy.close.pct_change().reindex(r.index).fillna(0)
    R = np.c_[r.values, m.values]; T = len(R); H = 2520; B = 20; rng = np.random.default_rng(1); P = 10000
    starts = rng.integers(0, T - B, size=(P, H // B))
    idx = (starts[:, :, None] + np.arange(B)).reshape(P, -1)
    paths = np.cumprod(1 + R[idx], axis=1)  # P x H x 2
    fin = paths[:, -1, :]; mdd = (paths / np.maximum.accumulate(paths, axis=1) - 1).min(axis=1)
    cagr = fin ** (252 / H) - 1
    out[tag] = dict(cagr_p5=np.percentile(cagr[:, 0], 5), cagr_p50=np.median(cagr[:, 0]), cagr_p95=np.percentile(cagr[:, 0], 95),
                    p_loss=(fin[:, 0] < 1).mean(), p_double=(fin[:, 0] >= 2).mean(), p_ruin50=(mdd[:, 0] <= -0.5).mean(),
                    mdd_p50=np.median(mdd[:, 0]), mdd_p5=np.percentile(mdd[:, 0], 5), p_beat_spy=(fin[:, 0] > fin[:, 1]).mean(),
                    spy_cagr_p50=np.median(cagr[:, 1]), spy_mdd_p50=np.median(mdd[:, 1]), spy_p_double=(fin[:, 1] >= 2).mean())
    print(tag, {k: round(float(v), 3) for k, v in out[tag].items()})
json.dump(out, open("montecarlo.json", "w"), indent=1, default=float)
