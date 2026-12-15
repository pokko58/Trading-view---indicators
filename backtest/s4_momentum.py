"""Momentum relativo cross-sectional sui membri storici dell'S&P 500.
A fine mese (chiusura t) classifica per C[t-skip]/C[t-look]-1, compra i top N in parti uguali alla chiusura del giorno dopo
(1 giorno di ritardo), tiene fino al ribilanciamento successivo. Titolo senza piu' dati: valore congelato (cash)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
def run_mom(cal, MEM, C, N=10, look=252, skip=21, cost=0.001, start="2010-01-01", end=None, mode="mom", seed=0, cap=10000.0):
    rng = np.random.default_rng(seed); T, K = C.shape
    t0 = cal.searchsorted(pd.Timestamp(start)); t1 = len(cal) - 1 if end is None else cal.searchsorted(pd.Timestamp(end), "right") - 1
    month = cal.to_period("M"); is_me = np.r_[month[1:] != month[:-1], True]
    vals = np.zeros(K); cash = cap; eq = np.full(T, np.nan); turn = []; held_names = []
    lastc = np.full(K, np.nan)
    pending = None
    for t in range(t0, t1 + 1):
        v = ~np.isnan(C[t])
        # rivaluta posizioni
        if t > t0:
            r = np.where(v & ~np.isnan(lastc), C[t] / lastc, 1.0); vals *= r
        lastc = np.where(v, C[t], lastc)
        E = cash + vals.sum()
        if pending is not None:
            w = np.zeros(K); sel = [j for j in pending if v[j]]
            if sel: w[sel] = 1.0 / len(sel)
            new = w * E; tv = np.abs(new - vals).sum(); c = tv * cost
            turn.append(tv / E); vals = new * (1 - c / E) if E > 0 else new; cash = E - vals.sum() - c if not sel else 0.0
            if not sel: vals = np.zeros(K); cash = E - c
            held_names.append(sel); pending = None
            E = cash + vals.sum()
        eq[t] = E
        if is_me[t] and t >= look and t < t1:
            elig = MEM[t] & v & ~np.isnan(C[t - look]) & ~np.isnan(C[t - skip])
            idx = np.flatnonzero(elig)
            if mode == "mom":
                sc = C[t - skip, idx] / C[t - look, idx] - 1; pending = list(idx[np.argsort(-sc)[:N]])
            elif mode == "random":
                pending = list(rng.choice(idx, size=min(N, len(idx)), replace=False))
            elif mode == "ew":
                pending = list(idx)
            elif mode == "lowmom":
                sc = C[t - skip, idx] / C[t - look, idx] - 1; pending = list(idx[np.argsort(sc)[:N]])
    e = pd.Series(eq, index=cal).iloc[t0:t1 + 1]
    return e, float(np.mean(turn) * 12)  # turnover annuo (somma acquisti+vendite / equity)
if __name__ == "__main__":
    import json
    cal, names, MEM, P = panel(); C = P["C"]; spy = load("/tmp/bt/data/SPY.json").close
    R = {}
    def rec(name, e, to): R[name] = dict(full_stats(e, spy), turnover=to)
    for N in [10, 20, 50]:
        e, to = run_mom(cal, MEM, C, N=N); rec(f"mom12_1_N{N}", e, to)
        if N == 10: e.to_pickle("/tmp/sp/eq_mom10.pkl")
    for nm, lk, sk in [("mom6_1", 126, 21), ("mom12_0", 252, 0), ("mom3_0", 63, 0)]:
        e, to = run_mom(cal, MEM, C, N=20, look=lk, skip=sk); rec(nm + "_N20", e, to)
    e, to = run_mom(cal, MEM, C, mode="ew"); rec("equal_weight_universe", e, to); e.to_pickle("/tmp/sp/eq_ew.pkl")
    e, to = run_mom(cal, MEM, C, N=20, mode="lowmom"); rec("loser_N20", e, to)
    rnd = []
    for sd in range(100):
        e, to = run_mom(cal, MEM, C, N=20, mode="random", seed=sd); rnd.append(full_stats(e, spy))
    R["random_N20"] = {k: float(np.mean([x[k] for x in rnd])) for k in rnd[0]}
    R["random_N20_p95_cagr"] = float(np.percentile([x["cagr"] for x in rnd], 95)); R["random_N20_p95_sharpe"] = float(np.percentile([x["sharpe"] for x in rnd], 95))
    R["random_share_cagr_ge_mom20"] = float(np.mean([x["cagr"] >= R["mom12_1_N20"]["cagr"] for x in rnd]))
    R["random_share_sharpe_ge_mom20"] = float(np.mean([x["sharpe"] >= R["mom12_1_N20"]["sharpe"] for x in rnd]))
    for nm, s, en in [("IS", "2010-01-01", "2018-12-31"), ("OOS", "2019-01-01", None)]:
        for N in [10, 20]:
            e, to = run_mom(cal, MEM, C, N=N, start=s, end=en); rec(f"{nm}_mom_N{N}", e, to)
        e, _ = run_mom(cal, MEM, C, mode="ew", start=s, end=en); rec(f"{nm}_ew", e, 0)
        R[f"{nm}_spy"] = full_stats(bh(spy, s, en), spy)
    for nm, cst in [("cost_opt", 0.0002), ("cost_stress", 0.004)]:
        e, to = run_mom(cal, MEM, C, N=20, cost=cst); rec(f"mom20_{nm}", e, to)
    e = pd.read_pickle("/tmp/sp/eq_mom10.pkl"); R["mom10_yearly"] = e.resample("YE").last().pct_change().dropna().round(4).to_dict()
    R["spy"] = full_stats(bh(spy, "2010-01-01"), spy)
    json.dump({k: ({str(a): b for a, b in v.items()} if isinstance(v, dict) else v) for k, v in R.items()}, open("/tmp/bt/s4_momentum.json", "w"), indent=1)
    for k, v in R.items():
        if isinstance(v, dict) and "cagr" in v: print(k, {a: round(v[a], 3) for a in ["cagr", "vol", "sharpe", "mdd", "beta", "alpha"]}, round(v.get("turnover", 0), 2))
        else: print(k, v if not isinstance(v, dict) else "")
