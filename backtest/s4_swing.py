"""Portafoglio a slot per strategie di swing (RSI(2) e breakout) sui membri storici dell'S&P 500.
Segnale a chiusura t -> ingresso all'apertura t+1 con 1/N dell'equity; uscita segnalata a chiusura -> apertura successiva.
Trailing stop opzionale (massima chiusura dall'ingresso - k*ATR, verificato a chiusura). Segnali in eccesso: scelta casuale."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
import math
def ind(P):
    C = pd.DataFrame(P["C"]); H = pd.DataFrame(P["H"]); L = pd.DataFrame(P["L"])
    out = dict(sma200=C.rolling(200).mean().to_numpy(), sma5=C.rolling(5).mean().to_numpy(), sma50=C.rolling(50).mean().to_numpy())
    d = C.diff(); up = d.clip(lower=0); dn = -d.clip(upper=0)
    au = up.ewm(alpha=1/2, adjust=False, min_periods=2).mean(); ad = dn.ewm(alpha=1/2, adjust=False, min_periods=2).mean()
    out["rsi2"] = (100 - 100 / (1 + au / ad)).to_numpy()
    pc = C.shift(); tr = np.maximum.reduce([(H - L).to_numpy(), (H - pc).abs().to_numpy(), (L - pc).abs().to_numpy()])
    out["atr"] = pd.DataFrame(tr).ewm(alpha=1/14, adjust=False, min_periods=14).mean().to_numpy()
    m20 = C.rolling(20).mean(); sd20 = C.rolling(20).std(); bbw = (4 * sd20 / m20)
    pct = bbw.rolling(126).rank(pct=True)
    out["squeeze"] = (pct <= 0.2).rolling(5).max().fillna(0).astype(bool).to_numpy()
    out["hh50"] = C.rolling(50).max().shift(1).to_numpy()
    vol = pd.DataFrame(P["V"]); out["vrel"] = (vol / vol.rolling(20).mean()).to_numpy()
    return out
def signals(P, MEM, I, kind, **kw):
    C = P["C"]
    with np.errstate(invalid="ignore"):
        trend = C > I["sma200"]
        if kind == "rsi2":
            E = trend & (I["rsi2"] < kw.get("thr", 10)); X = C > I["sma5"]; base = trend
        elif kind == "breakout":
            E = trend & I["squeeze"] & (C > I["hh50"])
            if kw.get("vol_confirm"): E &= I["vrel"] > 1.5
            X = C < I["sma50"]; base = trend
    return E & MEM, X, base & MEM
def run_swing(cal, P, MEM, I, E, X, N=10, cost=0.001, start="2010-01-01", end=None, max_bars=None, trail=None,
              seed=0, random_base=None, random_prob=None, cap=10000.0):
    rng = np.random.default_rng(seed); O, C = P["O"], P["C"]; T, K = C.shape
    t0 = cal.searchsorted(pd.Timestamp(start)); t1 = T - 1 if end is None else cal.searchsorted(pd.Timestamp(end), "right") - 1
    lastv = (~np.isnan(C)).cumsum(0); lastidx = np.array([np.flatnonzero(~np.isnan(C[:, j]))[-1] if (~np.isnan(C[:, j])).any() else -1 for j in range(K)])
    cash = cap; pos = {}; pin = set(); pout = set(); trades = []; eq = np.full(T, np.nan); lastc = np.full(K, np.nan)
    def close(j, px, t):
        nonlocal cash
        p = pos.pop(j); cash += p["q"] * px * (1 - cost); trades.append(dict(j=j, t_in=p["t"], t_out=t, ret=px * (1 - cost) / (p["px"] * (1 + cost)) - 1))
    for t in range(t0, t1 + 1):
        v = ~np.isnan(C[t]); lastc[v] = C[t][v]
        for j in list(pout):
            if j in pos and v[j] and not np.isnan(O[t, j]): close(j, O[t, j], t)
        pout.clear()
        Eq = cash + sum(p["q"] * lastc[j] for j, p in pos.items())
        for j in list(pin):
            if v[j] and not np.isnan(O[t, j]) and len(pos) < N:
                alloc = min(Eq / N, cash); q = alloc / (O[t, j] * (1 + cost))
                if q > 0: cash -= q * O[t, j] * (1 + cost); pos[j] = dict(q=q, px=O[t, j], t=t, hi=O[t, j])
        pin.clear()
        eq[t] = cash + sum(p["q"] * lastc[j] for j, p in pos.items())
        for j, p in list(pos.items()):
            if lastidx[j] <= t: close(j, lastc[j], t); continue
            if not v[j]: continue
            p["hi"] = max(p["hi"], C[t, j])
            if X[t, j] or (max_bars and t - p["t"] + 1 >= max_bars) or (trail and C[t, j] < p["hi"] - trail * I_atr[t, j]): pout.add(j)
        free = N - len(pos) + len(pout)
        if free > 0 and t < t1:
            if random_prob is None: cand = np.flatnonzero(E[t])
            else: cand = np.flatnonzero(random_base[t] & (rng.random(K) < random_prob))
            cand = [j for j in cand if j not in pos and lastidx[j] > t]; rng.shuffle(cand)
            pin.update(cand[:free])
    for j in list(pos): close(j, lastc[j], t1)
    return pd.Series(eq, index=cal).iloc[t0:t1 + 1], pd.DataFrame(trades)
I_atr = None
if __name__ == "__main__":
    import json
    cal, names, MEM, P = panel(); spy = load("/tmp/bt/data/SPY.json").close
    I = ind(P); I_atr = I["atr"]; R = {}
    def tstats(tr):
        if len(tr) == 0: return {}
        w = tr[tr.ret > 0]; L = tr[tr.ret <= 0]
        return dict(n=len(tr), win=len(w) / len(tr), exp=tr.ret.mean(), pf=w.ret.sum() / -L.ret.sum(), hold=(tr.t_out - tr.t_in).mean())
    def rec(nm, e, tr): R[nm] = dict(full_stats(e, spy), **tstats(tr)); return R[nm]
    for kind, kw, rk in [("rsi2", {}, dict(max_bars=10)), ("breakout", {}, dict(trail=3.0))]:
        E, X, base = signals(P, MEM, I, kind, **kw)
        rate = E[cal.searchsorted(pd.Timestamp("2010-01-01")):].sum() / max(1, base[cal.searchsorted(pd.Timestamp("2010-01-01")):].sum())
        for N in [10, 20]:
            for sd in range(3):
                e, tr = run_swing(cal, P, MEM, I, E, X, N=N, seed=sd, **rk); rec(f"{kind}_N{N}_s{sd}", e, tr)
        for nm, s, en in [("IS", "2010-01-01", "2018-12-31"), ("OOS", "2019-01-01", None)]:
            e, tr = run_swing(cal, P, MEM, I, E, X, N=10, start=s, end=en, **rk); rec(f"{kind}_{nm}", e, tr)
        for nm, cst in [("opt", 0.0002), ("stress", 0.004)]:
            e, tr = run_swing(cal, P, MEM, I, E, X, N=10, cost=cst, **rk); rec(f"{kind}_cost_{nm}", e, tr)
        nul = []
        for sd in range(20):
            e, tr = run_swing(cal, P, MEM, I, E, X, N=10, seed=100 + sd, random_base=base, random_prob=rate, **rk); nul.append(dict(full_stats(e, spy), **tstats(tr)))
        R[f"{kind}_null"] = {k: float(np.nanmean([x.get(k, np.nan) for x in nul])) for k in ["cagr", "sharpe", "mdd", "exp", "n"]}
        ref = np.mean([R[f"{kind}_N10_s{s}"]["cagr"] for s in range(3)]); refs = np.mean([R[f"{kind}_N10_s{s}"]["sharpe"] for s in range(3)])
        R[f"{kind}_null_share_cagr_ge"] = float(np.mean([x["cagr"] >= ref for x in nul])); R[f"{kind}_null_share_sharpe_ge"] = float(np.mean([x["sharpe"] >= refs for x in nul]))
        R[f"{kind}_signal_rate"] = float(rate)
    E, X, base = signals(P, MEM, I, "breakout", vol_confirm=True); e, tr = run_swing(cal, P, MEM, I, E, X, N=10, trail=3.0); rec("breakout_volconfirm", e, tr)
    E, X, base = signals(P, MEM, I, "breakout"); e, tr = run_swing(cal, P, MEM, I, E, X, N=10, trail=2.0); rec("breakout_trail2", e, tr)
    e, tr = run_swing(cal, P, MEM, I, E, X, N=10, trail=None); rec("breakout_notrail", e, tr)
    E, X, base = signals(P, MEM, I, "rsi2", thr=5); e, tr = run_swing(cal, P, MEM, I, E, X, N=10, max_bars=10); rec("rsi2_thr5", e, tr)
    json.dump(R, open("/tmp/bt/s4_swing.json", "w"), indent=1)
    for k, v in R.items(): print(k, {a: round(v[a], 4) for a in v if a in ["cagr", "vol", "sharpe", "mdd", "beta", "alpha", "n", "win", "exp", "hold"]} if isinstance(v, dict) else round(v, 4))
