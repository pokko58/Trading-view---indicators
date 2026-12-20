"""G87E su tutti i titoli dell'S&P 500 storico (fja05680/sp500 + Yahoo), segnali solo quando il titolo era nell'indice.
Ogni titolo ha 1 unità di capitale di riferimento; il portafoglio è la media equal-weight sui membri del giorno."""
import sys, os, json, pickle
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import numpy as np, pandas as pd
from multiprocessing import Pool
from g87_bt import run
from universe import load_universe
U = None
COSTS = dict(zero=dict(com=0.0, slip=0.0, borrow=0.0), script=dict(com=0.0005, slip=0.0, borrow=0.0),
             base=dict(com=0.0005, slip=0.0005, borrow=0.005), stress=dict(com=0.001, slip=0.0015, borrow=0.02))
def init():
    global U
    U, _ = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
def one(a):
    tk, kw = a; df, al = U[tk]
    if df.index[-1] < pd.Timestamp(kw.get("start", "2001-01-01")): return None
    kw = dict(kw)
    if "seed" in kw: kw["seed"] = abs(hash((tk, kw["seed"]))) % 2**32
    S, tr = run(df, allowed=al, **kw)
    if S is None: return None
    mem = pd.Series(al, index=df.index).reindex(S.index).fillna(False)
    return tk, S, mem, tr.assign(tk=tk) if len(tr) else tr
def pooled(pool, names, kw):
    res = [r for r in pool.map(one, [(t, kw) for t in names], chunksize=8) if r is not None]
    P = pd.concat({tk: S for tk, S, m, tr in res}, axis=1).fillna(0.0)
    M = pd.concat({tk: m for tk, S, m, tr in res}, axis=1).fillna(False)
    port = P.sum(1) / M.sum(1).clip(lower=1)
    trs = pd.concat([tr for *_, tr in res if len(tr)], ignore_index=True)
    return port, trs[["tk", "side", "entry", "exit", "ret", "bars", "why", "f"]]
if __name__ == "__main__":
    init(); names = sorted(U); print("titoli", len(names))
    out = {}
    with Pool(4, initializer=init) as pool:
        for cn in COSTS:
            out[("tv", cn)] = pooled(pool, names, dict(**COSTS[cn]))
            out[("daily", cn)] = pooled(pool, names, dict(**COSTS[cn], model=1))
            print(cn, flush=True)
        out[("clean", "base")] = pooled(pool, names, dict(**COSTS["base"], entry_mode=1))
        out[("clean_daily", "base")] = pooled(pool, names, dict(**COSTS["base"], entry_mode=1, model=1))
        pl = (out[("tv", "base")][1].side > 0).mean(); print("quota long", pl)
        for sd in range(20):
            out[("rand", sd)] = pooled(pool, names, dict(**COSTS["base"], entry_mode=2, seed=sd, plong=pl))
            out[("rand_daily", sd)] = pooled(pool, names, dict(**COSTS["base"], entry_mode=2, model=1, seed=sd, plong=pl))
        print("random", flush=True)
        sens = {}
        for m in [0, 1]:
            for k, vals in dict(trailMult=[0.1, 0.2, 0.3, 0.5, 1.0], stopMult=[1.0, 1.5, 2.0, 3.0], maxBars=[2, 5, 10, 20]).items():
                for v in vals:
                    port, trs = pooled(pool, names, dict(**COSTS["base"], model=m, **{k: v}))
                    sens[(m, k, v)] = (port, trs.groupby("side").ret.agg(["count", "mean"]))
        out["sens"] = sens
    pickle.dump(out, open("/tmp/g87/pooled.pkl", "wb"))
    print("fatto")
