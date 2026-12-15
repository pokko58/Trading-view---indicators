"""Trend 10 mesi e breakout di volatilita' sui titoli volatili dell'S&P 500 storico.
Titolo volatile = nel quintile piu' alto di volatilita' realizzata a 252 giorni tra i membri dell'indice quel giorno (solo dati passati)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
import s4_swing as SW
import json

def volmask(C, MEM, q=0.8, win=252):
    r = pd.DataFrame(C).pct_change(fill_method=None)
    vol = r.rolling(win, min_periods=200).std().to_numpy() * np.sqrt(252)
    vm = np.where(MEM, vol, np.nan)
    thr = np.nanquantile(vm, q, axis=1)
    with np.errstate(invalid="ignore"):
        return (vm >= thr[:, None]) & MEM, vol

def run_monthly(cal, C, select, cost=0.001, start="2010-01-01", end=None, seed=0, cap=1.0):
    """select(t, rng) -> (lista titoli, frazione di capitale per titolo). Ribilanciamento sulla chiusura del giorno dopo fine mese."""
    rng = np.random.default_rng(seed); T, K = C.shape
    t0 = cal.searchsorted(pd.Timestamp(start)); t1 = T - 1 if end is None else cal.searchsorted(pd.Timestamp(end), "right") - 1
    m = cal.to_period("M"); is_me = np.r_[m[1:] != m[:-1], True]
    vals = np.zeros(K); cash = cap; eq = np.full(T, np.nan); lastc = np.full(K, np.nan); pend = None; turn = []; expo = []
    for t in range(t0, t1 + 1):
        v = ~np.isnan(C[t])
        if t > t0: vals *= np.where(v & ~np.isnan(lastc), C[t] / lastc, 1.0)
        lastc = np.where(v, C[t], lastc); E = cash + vals.sum()
        if pend is not None:
            sel, w = pend; sel = [j for j in sel if v[j]]; new = np.zeros(K); new[sel] = w * E
            tv = np.abs(new - vals).sum(); c = tv * cost; vals = new; cash = E - new.sum() - c; turn.append(tv / E); pend = None
        eq[t] = cash + vals.sum(); expo.append(vals.sum() / max(eq[t], 1e-12))
        if is_me[t] and t < t1: pend = select(t, rng)
    return pd.Series(eq, index=cal).iloc[t0:t1 + 1], float(np.mean(turn) * 12), float(np.mean(expo))

if __name__ == "__main__":
    cal, names, MEM, P = panel(); C = P["C"]; spy = load("/tmp/bt/data/SPY.json").close
    VM, VOL = volmask(C, MEM)
    me_close = pd.DataFrame(C, index=cal).resample("ME").last()
    sma10 = me_close.rolling(10, min_periods=10).mean()
    # mappa giorno -> valore di fine mese corrente (sul giorno di fine mese = chiusura del mese)
    per = cal.to_period("M")
    s10 = sma10.reindex(per.to_timestamp("M")).to_numpy()
    R = {}; rec = lambda nm, out: R.__setitem__(nm, dict(full_stats(out[0], spy), turnover=out[1], exposure=out[2]))
    def basket(t, rng):
        idx = np.flatnonzero(VM[t] & ~np.isnan(C[t])); return list(idx), 1.0 / max(1, len(idx))
    def trend(t, rng):
        idx = np.flatnonzero(VM[t] & ~np.isnan(C[t])); ok = [j for j in idx if not np.isnan(s10[t, j]) and C[t, j] > s10[t, j]]
        return ok, 1.0 / max(1, len(idx))
    def rnd_trend(t, rng):
        idx = np.flatnonzero(VM[t] & ~np.isnan(C[t])); k = sum(1 for j in idx if not np.isnan(s10[t, j]) and C[t, j] > s10[t, j])
        return list(rng.choice(idx, size=k, replace=False)) if k else [], 1.0 / max(1, len(idx))
    def trend_all(t, rng):  # stesso filtro su tutto l'indice, per confronto
        idx = np.flatnonzero(MEM[t] & ~np.isnan(C[t])); ok = [j for j in idx if not np.isnan(s10[t, j]) and C[t, j] > s10[t, j]]
        return ok, 1.0 / max(1, len(idx))
    def basket_all(t, rng):
        idx = np.flatnonzero(MEM[t] & ~np.isnan(C[t])); return list(idx), 1.0 / max(1, len(idx))
    rec("vol_basket_bh", run_monthly(cal, C, basket)); rec("vol_trend10m", run_monthly(cal, C, trend))
    run_monthly(cal, C, trend)[0].to_pickle("/tmp/sp/eq_voltrend.pkl")
    rec("all_basket_ew", run_monthly(cal, C, basket_all)); rec("all_trend10m", run_monthly(cal, C, trend_all))
    R["spy"] = full_stats(bh(spy, "2010-01-01"), spy)
    for nm, s, en in [("IS", "2010-01-01", "2018-12-31"), ("OOS", "2019-01-01", None)]:
        rec(f"{nm}_vol_basket", run_monthly(cal, C, basket, start=s, end=en)); rec(f"{nm}_vol_trend", run_monthly(cal, C, trend, start=s, end=en))
        R[f"{nm}_spy"] = full_stats(bh(spy, s, en), spy)
    for nm, cst in [("opt", 0.0002), ("stress", 0.004)]:
        rec(f"vol_trend_cost_{nm}", run_monthly(cal, C, trend, cost=cst)); rec(f"vol_basket_cost_{nm}", run_monthly(cal, C, basket, cost=cst))
    nul = [full_stats(run_monthly(cal, C, rnd_trend, seed=s)[0], spy) for s in range(50)]
    R["vol_trend_null"] = {k: float(np.mean([x[k] for x in nul])) for k in ["cagr", "sharpe", "mdd", "vol"]}
    for k in ["cagr", "sharpe", "mdd"]:
        R[f"vol_trend_null_share_{k}_ge"] = float(np.mean([x[k] >= R["vol_trend10m"][k] for x in nul]))
    # quanti titoli nel paniere e chi ci finisce piu' spesso
    t0 = cal.searchsorted(pd.Timestamp("2010-01-01")); R["basket_size_mean"] = float(VM[t0:].sum(1).mean())
    freq = VM[t0:].sum(0); top = np.argsort(-freq)[:15]; R["most_frequent"] = [names[j] for j in top]
    # ---- breakout ristretto ai volatili
    I = SW.ind(P); SW.I_atr = I["atr"]
    E, X, base = SW.signals(P, MEM, I, "breakout"); Ev = E & VM; basev = base & VM
    t0 = cal.searchsorted(pd.Timestamp("2010-01-01")); rate = Ev[t0:].sum() / max(1, basev[t0:].sum())
    def tst(tr):
        w = tr[tr.ret > 0]; L = tr[tr.ret <= 0]
        return dict(n=len(tr), win=len(w) / len(tr), exp=tr.ret.mean(), pf=w.ret.sum() / -L.ret.sum(), hold=(tr.t_out - tr.t_in).mean())
    for N in [10, 20]:
        rs = []
        for sd in range(3):
            e, tr = SW.run_swing(cal, P, MEM, I, Ev, X, N=N, seed=sd, trail=3.0); rs.append(dict(full_stats(e, spy), **tst(tr)))
        R[f"vol_breakout_N{N}"] = {k: float(np.mean([x[k] for x in rs])) for k in rs[0]}
        R[f"vol_breakout_N{N}_range_cagr"] = [float(min(x["cagr"] for x in rs)), float(max(x["cagr"] for x in rs))]
    for nm, s, en in [("IS", "2010-01-01", "2018-12-31"), ("OOS", "2019-01-01", None)]:
        e, tr = SW.run_swing(cal, P, MEM, I, Ev, X, N=10, start=s, end=en, trail=3.0); R[f"{nm}_vol_breakout"] = dict(full_stats(e, spy), **tst(tr))
    for nm, cst in [("opt", 0.0002), ("stress", 0.004)]:
        e, tr = SW.run_swing(cal, P, MEM, I, Ev, X, N=10, cost=cst, trail=3.0); R[f"vol_breakout_cost_{nm}"] = dict(full_stats(e, spy), **tst(tr))
    nul = []
    for sd in range(20):
        e, tr = SW.run_swing(cal, P, MEM, I, Ev, X, N=10, seed=200 + sd, random_base=basev, random_prob=rate, trail=3.0); nul.append(dict(full_stats(e, spy), **tst(tr)))
    R["vol_breakout_null"] = {k: float(np.mean([x[k] for x in nul])) for k in ["cagr", "sharpe", "mdd", "exp", "n"]}
    for k in ["cagr", "sharpe"]:
        R[f"vol_breakout_null_share_{k}_ge"] = float(np.mean([x[k] >= R["vol_breakout_N10"][k] for x in nul]))
    json.dump(R, open("/tmp/bt/s5_volatile.json", "w"), indent=1, default=float)
    for k, v in R.items(): print(k, {a: round(v[a], 3) for a in v if a in ["cagr", "vol", "sharpe", "mdd", "beta", "alpha", "turnover", "exposure", "n", "win", "exp", "hold"]} if isinstance(v, dict) else v)
