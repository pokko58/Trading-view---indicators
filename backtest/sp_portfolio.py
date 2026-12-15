"""Simulazione di portafoglio sull'S&P 500 storico: max N posizioni, rischio % per trade,
stesse regole e stessa esecuzione di bt.py. Se i segnali superano gli slot liberi si sceglie a caso (seed)."""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bt import *
from universe import load_universe

def prepare(U, cal, p=DEFAULT):
    K = len(U); Tn = len(cal); names = list(U)
    A = {k: np.full((Tn, K), np.nan) for k in ["o", "h", "l", "c", "ss", "atr", "rsi"]}
    SIG = np.zeros((Tn, K), bool); LASTI = np.zeros(K, int)
    for j, tk in enumerate(names):
        df, allowed = U[tk]
        sf = df.close.rolling(p["sma_fast"]).mean(); ss = df.close.rolling(p["sma_slow"]).mean()
        rsi = rsi_wilder(df.close, p["rsi_len"]); atr = atr_wilder(df, p["atr_len"])
        r1 = df.close > ss
        r2 = (sf > ss) & (ss > ss.shift(p["slope_look"]))
        r3 = (rsi.shift(1) <= p["rsi_entry"]) & (rsi > p["rsi_entry"])
        r4 = df.close > df.open
        sig = (r1 & r2 & r3 & r4 & pd.Series(allowed, index=df.index)).fillna(False)
        pos = cal.get_indexer(df.index); ok = pos >= 0
        for k, s in [("o", df.open), ("h", df.high), ("l", df.low), ("c", df.close), ("ss", ss), ("atr", atr), ("rsi", rsi)]:
            A[k][pos[ok], j] = s.to_numpy()[ok]
        SIG[pos[ok], j] = sig.to_numpy()[ok]
        LASTI[j] = pos[ok].max()
    return names, A, SIG, LASTI

def simulate(cal, A, SIG, LASTI, N=10, risk_pct=1.0, start="2010-01-01", end=None, seed=0, random_prob=None,
             commission=0.0005, slip=0.0005, capital=10000.0, p=DEFAULT):
    rng = np.random.default_rng(seed)
    o, h, l, c, ss, atr = A["o"], A["h"], A["l"], A["c"], A["ss"], A["atr"]
    Tn, K = c.shape; t0 = cal.searchsorted(pd.Timestamp(start)); t1 = Tn - 1 if end is None else cal.searchsorted(pd.Timestamp(end), "right") - 1
    cash = capital; pos = {}; pend_in = {}; pend_out = set(); trades = []; eq = np.full(Tn, np.nan)
    lastc = np.full(K, np.nan)
    def close_pos(j, px, t, why):
        nonlocal cash
        P = pos.pop(j); cash += P["q"] * px * (1 - commission)
        trades.append(dict(j=j, entry_t=P["t"], exit_t=t, R=(px - P["epx"]) / P["risk"],
                           ret=px * (1 - commission) / (P["epx"] * (1 + commission)) - 1, why=why))
    for t in range(t0, t1 + 1):
        valid = ~np.isnan(c[t]); lastc[valid] = c[t][valid]
        for j in list(pend_out):
            if j in pos and valid[j]: close_pos(j, o[t, j] * (1 - slip), t, "segnale"); pend_out.discard(j)
        for j, (q, stop, tgt, risk) in list(pend_in.items()):
            del pend_in[j]
            if not valid[j]: continue
            px = o[t, j] * (1 + slip)
            q = min(q, math.floor(cash / (px * (1 + commission))))
            if q > 0:
                cash -= q * px * (1 + commission); pos[j] = dict(q=q, epx=px, stop=stop, tgt=tgt, risk=risk, t=t)
        for j in list(pos):
            if not valid[j]: continue
            P = pos[j]
            if o[t, j] <= P["stop"]: close_pos(j, o[t, j] * (1 - slip), t, "stop")
            elif o[t, j] >= P["tgt"]: close_pos(j, o[t, j], t, "target")
            elif l[t, j] <= P["stop"]: close_pos(j, P["stop"] * (1 - slip), t, "stop")
            elif h[t, j] >= P["tgt"]: close_pos(j, P["tgt"], t, "target")
        equity = cash + sum(P["q"] * lastc[j] for j, P in pos.items()); eq[t] = equity
        for j, P in list(pos.items()):
            if LASTI[j] <= t: close_pos(j, lastc[j], t, "fine dati"); continue
            if not valid[j]: continue
            if c[t, j] < ss[t, j]: pend_out.add(j)
            elif t - P["t"] >= p["max_bars"]: pend_out.add(j)
        free = N - len(pos) - len(pend_in) + len([j for j in pend_out if j in pos])
        if free > 0 and t < t1:
            if random_prob is None: cand = np.flatnonzero(SIG[t])
            else: cand = np.flatnonzero(valid & ~np.isnan(ss[t]) & ~np.isnan(atr[t]) & (rng.random(K) < random_prob))
            cand = [j for j in cand if j not in pos and j not in pend_in and LASTI[j] > t]
            rng.shuffle(cand)
            for j in cand[:free]:
                stop = c[t, j] - p["atr_mult"] * atr[t, j]; rpu = c[t, j] - stop
                if not rpu > 0: continue
                q = math.floor(min(equity * risk_pct / 100 / rpu, equity / N / c[t, j]))
                if q > 0: pend_in[j] = (q, stop, c[t, j] + p["rr"] * rpu, rpu)
    for j in list(pos): close_pos(j, lastc[j], t1, "fine test")
    eq = pd.Series(eq, index=cal).iloc[t0:t1 + 1].ffill()
    return eq, pd.DataFrame(trades)

if __name__ == "__main__":
    U, rep = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
    spy = load("/tmp/bt/data/SPY.json"); cal = spy.index[spy.index >= "2008-01-01"]
    names, A, SIG, LASTI = prepare(U, cal)
    pd.to_pickle((names, A, SIG, LASTI, cal), "/tmp/sp/prepared.pkl")
    print("prepared", SIG.sum())
