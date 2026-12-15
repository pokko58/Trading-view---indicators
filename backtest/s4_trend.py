"""Trend following su SPY: investito solo se sopra SMA. Segnale a chiusura, switch all'apertura successiva.
Varianti: SMA 200 giorni (controllo giornaliero), SMA 10 mesi (controllo a fine mese). Cash a 0%."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from s4_common import *
def run_trend(df, mode="d200", cost=0.001, start="2001-01-01", end=None, band=0.0, sig_override=None):
    o, c = df.open.to_numpy(), df.close.to_numpy(); idx = df.index
    if mode == "d200":
        sma = df.close.rolling(200).mean().to_numpy(); sig = c > sma * (1 + band); check = np.ones(len(df), bool)
    else:
        me = df.close.resample("ME").last(); s10 = me.rolling(10).mean()
        m = idx.to_period("M"); is_me = np.r_[m[1:] != m[:-1], True]
        ref = s10.reindex(idx.to_period("M").to_timestamp("M")).to_numpy()
        sig = c > ref; check = is_me
    if sig_override is not None: sig = sig_override; check = np.ones(len(df), bool)
    t0 = idx.searchsorted(pd.Timestamp(start)); t1 = len(df) - 1 if end is None else idx.searchsorted(pd.Timestamp(end), "right") - 1
    eq = np.full(len(df), np.nan); E = 1.0; inpos = False; want = None; switches = 0; days_in = 0
    for t in range(t0, t1 + 1):
        if want is not None and want != inpos:
            if want: E *= (1 - cost); E *= c[t] / o[t]; inpos = True
            else: E *= o[t] / c[t - 1]; E *= (1 - cost); inpos = False
            switches += 1; want = None
        elif inpos and t > t0: E *= c[t] / c[t - 1]
        eq[t] = E; days_in += inpos
        if check[t] and not np.isnan(sig[t] if not isinstance(sig[t], (bool, np.bool_)) else 0): want = bool(sig[t])
    e = pd.Series(eq, index=idx).iloc[t0:t1 + 1]
    return e, switches, days_in / (t1 - t0 + 1)
if __name__ == "__main__":
    import json
    spy = load("/tmp/bt/data/SPY.json"); R = {}
    for st in ["2001-01-01", "2010-01-01"]:
        R[f"spy_{st[:4]}"] = full_stats(bh(spy.close, st), spy.close)
        for mode in ["d200", "m10"]:
            e, sw, ex = run_trend(spy, mode, start=st); R[f"{mode}_{st[:4]}"] = dict(full_stats(e, spy.close), switches=sw, exposure=ex)
            if st == "2001-01-01": e.to_pickle(f"/tmp/sp/eq_trend_{mode}.pkl")
    for nm, s, en in [("P1_2001_2009", "2001-01-01", "2009-12-31"), ("P2_2010_2018", "2010-01-01", "2018-12-31"), ("P3_2019_2026", "2019-01-01", None)]:
        R[f"{nm}_spy"] = full_stats(bh(spy.close, s, en), spy.close)
        for mode in ["d200", "m10"]:
            e, sw, ex = run_trend(spy, mode, start=s, end=en); R[f"{nm}_{mode}"] = dict(full_stats(e, spy.close), switches=sw, exposure=ex)
    for nm, cst in [("opt", 0.0002), ("stress", 0.004)]:
        for mode in ["d200", "m10"]:
            e, sw, ex = run_trend(spy, mode, cost=cst); R[f"{mode}_cost_{nm}"] = dict(full_stats(e, spy.close), switches=sw)
    for b in [0.01, 0.03]:
        e, sw, ex = run_trend(spy, "d200", band=b); R[f"d200_band{b}"] = dict(full_stats(e, spy.close), switches=sw, exposure=ex)
    for L in [100, 150, 250]:
        sma = spy.close.rolling(L).mean(); e, sw, ex = run_trend(spy, sig_override=(spy.close > sma).to_numpy()); R[f"d{L}"] = dict(full_stats(e, spy.close), switches=sw, exposure=ex)
    # nullo: stessi periodi dentro/fuori, ordine casuale delle durate
    e0, sw0, ex0 = run_trend(spy, "d200"); base = spy.close.rolling(200).mean()
    sig = (spy.close > base).to_numpy(); t0 = spy.index.searchsorted(pd.Timestamp("2001-01-01"))
    s = sig[t0:]; runs = []; cur = s[0]; L = 0
    for x in s:
        if x == cur: L += 1
        else: runs.append((cur, L)); cur = x; L = 1
    runs.append((cur, L)); ins = [l for v, l in runs if v]; outs = [l for v, l in runs if not v]
    rng = np.random.default_rng(0); nul = []
    for k in range(1000):
        a = rng.permutation(ins); b = rng.permutation(outs); seq = []
        for i in range(max(len(a), len(b))):
            if i < len(a): seq += [True] * a[i]
            if i < len(b): seq += [False] * b[i]
        so = np.r_[sig[:t0], np.array(seq[:len(s)], bool)]
        e, _, _ = run_trend(spy, sig_override=so); nul.append(full_stats(e, spy.close))
    R["null"] = {k: float(np.mean([x[k] for x in nul])) for k in ["cagr", "sharpe", "mdd", "vol"]}
    R["null_share_sharpe_ge"] = float(np.mean([x["sharpe"] >= R["d200_2001"]["sharpe"] for x in nul]))
    R["null_share_mdd_better"] = float(np.mean([x["mdd"] >= R["d200_2001"]["mdd"] for x in nul]))
    R["null_share_cagr_ge"] = float(np.mean([x["cagr"] >= R["d200_2001"]["cagr"] for x in nul]))
    json.dump(R, open("/tmp/bt/s4_trend.json", "w"), indent=1)
    for k, v in R.items(): print(k, {a: round(v[a], 3) for a in v if a in ["cagr", "vol", "sharpe", "mdd", "calmar", "switches", "exposure"]} if isinstance(v, dict) else v)
