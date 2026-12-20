"""Test 'pooled' sull'S&P 500 storico: ogni titolo simulato da solo (100% equity), segnali solo quando era nell'indice.
Confronto con ingressi casuali (stesso filtro di trend, stessa frequenza, stesse uscite)."""
import sys, os, json, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from macd_bt import *
from universe import load_universe
from multiprocessing import Pool
U = None
def init():
    global U
    U, _ = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
def one(args):
    tk, kw = args; df, al = U[tk]
    if df.index[-1] < pd.Timestamp(kw.get("start", "2000-01-01")): return None
    E, tr = run(df, allowed=al, **kw)
    if len(tr): tr = tr.assign(tk=tk)[["tk", "side", "entry", "exit", "ret", "R", "bars", "why"]]
    return tr
def pooled(pool, names, kw):
    res = [r for r in pool.map(one, [(t, kw) for t in names], chunksize=8) if r is not None and len(r)]
    return pd.concat(res, ignore_index=True) if res else pd.DataFrame()
if __name__ == "__main__":
    init(); names = sorted(U)
    with Pool(os.cpu_count(), initializer=init) as pool:
        out = {}
        # frequenza dei segnali per lato rispetto ai giorni idonei
        cnt = np.zeros(4)
        for tk in names:
            df, al = U[tk]; L, S, eL, eS, a = signals(df, P0, al); w = (df.index >= "2000-01-01")
            cnt += [L[w].sum(), (eL & al)[w].sum(), S[w].sum(), (eS & al)[w].sum()]
        rl, rs = cnt[0] / cnt[1], cnt[2] / cnt[3]; print("freq", cnt, rl, rs)
        for cn in ["zero", "base", "stress"]:
            out[("sig", cn)] = pooled(pool, names, dict(**COSTS[cn]))
        for sd in range(20):
            out[("rand", sd)] = pooled(pool, names, dict(**COSTS["base"], rand=(rl, rs), seed=sd))
            print("seed", sd, flush=True)
    pickle.dump(out, open("/tmp/sp/macd_pooled.pkl", "wb"))
