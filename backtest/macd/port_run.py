import sys, os, pickle, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from portfolio import *
from multiprocessing import Pool
names, A, last, cal = pickle.load(open("/tmp/sp/macd_prep.pkl", "rb"))
spy = load("/tmp/bt/data/SPY.json"); urth = load("/tmp/bt/data/URTH.json")
# frequenze per gli ingressi casuali
w = cal >= pd.Timestamp("2001-01-01")
rl = A["L"][w].sum() / A["eL"][w].sum(); rs = A["S"][w].sum() / A["eS"][w].sum()
def job(a):
    tag, kw = a; E, tr, ex = simulate(cal, A, last, **kw)
    out = {}
    for s0 in ["2001-01-01", "2010-01-01"]:
        e = E[E.index >= s0]; f = full(e / e.iloc[0], spy.close)
        if len(tr):
            t = tr[cal[tr.entry_t] >= pd.Timestamp(s0)]; f.update(dict(n=len(t), win=(t.ret > 0).mean(), exp=t.ret.mean(), hold=(t.exit_t - t.entry_t).mean()))
        f.update(dict(expo_long=ex.long[ex.index >= s0].mean(), expo_short=ex.short[ex.index >= s0].mean()))
        out[s0] = f
    return tag, out, (E if kw.get("rand") is None else None), (tr if kw.get("rand") is None else None)
jobs = []
for N in [5, 10, 20]:
    for sides in ["L", "S", "LS"]:
        for cn in ["zero", "base", "stress"] if (N == 10) else ["base"]:
            jobs.append((f"N{N}_{sides}_{cn}", dict(N=N, sides=sides, **COSTS[cn])))
        for sd in range(10):
            jobs.append((f"N{N}_{sides}_rand{sd}", dict(N=N, sides=sides, rand=(rl, rs), seed=sd, **COSTS["base"])))
with Pool(4) as p: R = p.map(job, jobs)
res = {t: o for t, o, _, _ in R}; keep = {t: (E, tr) for t, _, E, tr in R if E is not None}
for b, x in [("SPY", spy), ("URTH", urth)]:
    for s0 in ["2001-01-01", "2010-01-01"]:
        c = x.close[x.index >= max(pd.Timestamp(s0), x.index[0])]
        res.setdefault(f"BH_{b}", {})[s0] = full(c / c.iloc[0], spy.close)
json.dump(res, open("portfolio_results.json", "w"), indent=1, default=float)
pickle.dump(keep, open("/tmp/sp/macd_port_keep.pkl", "wb"))
print("freq", rl, rs)
for s0 in ["2001-01-01", "2010-01-01"]:
    print("====", s0)
    for t, o in res.items():
        if "rand" in t: continue
        f = o[s0]; line = f"{t:16s} cagr {f['cagr']:.3f} sh {f['sharpe']:.2f} mdd {f['mdd']:.2f} beta {f['beta']:.2f} alpha {f['alpha']:.3f}"
        if "n" in f: line += f" n {f['n']} win {f['win']:.2f} exp {f['exp']:.4f} L {f['expo_long']:.2f} S {f['expo_short']:.2f}"
        rk = [res[k][s0] for k in res if k.startswith(t.rsplit('_', 1)[0] + "_rand")]
        if rk: line += f" | rand cagr {np.mean([r['cagr'] for r in rk]):.3f} sh {np.mean([r['sharpe'] for r in rk]):.2f} beats {sum(f['cagr'] > r['cagr'] for r in rk)}/10"
        print(line)
