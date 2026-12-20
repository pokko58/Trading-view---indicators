"""Portafoglio sull'S&P 500 storico con le regole MACD Luca: max N posizioni, ognuna 1/N dell'equity,
stesse regole di ingresso/uscita e stessa esecuzione di macd_bt.py. Se ci sono più segnali che slot liberi si sceglie a caso."""
import sys, os, math, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from macd_bt import *
from universe import load_universe

def prepare(cal, p=P0):
    U, rep = load_universe("/tmp/sp/members.csv", "/tmp/sp/px"); names = sorted(U); K = len(names); T = len(cal)
    A = {k: np.full((T, K), np.nan) for k in "ohlca"}; A["L"] = np.zeros((T, K), bool); A["S"] = np.zeros((T, K), bool)
    A["eL"] = np.zeros((T, K), bool); A["eS"] = np.zeros((T, K), bool); last = np.zeros(K, int)
    for j, tk in enumerate(names):
        df, al = U[tk]; L, S, eL, eS, atr = signals(df, p, al)
        pos = cal.get_indexer(df.index); ok = pos >= 0
        for k, s in zip("ohlca", [df.open.values, df.high.values, df.low.values, df.close.values, atr]): A[k][pos[ok], j] = s[ok]
        for k, s in [("L", L), ("S", S), ("eL", eL & al), ("eS", eS & al)]: A[k][pos[ok], j] = s[ok]
        last[j] = pos[ok].max() if ok.any() else -1
    return names, A, last, rep

def simulate(cal, A, last, N=10, sides="LS", start="2001-01-01", end=None, commission=0.0005, slip=0.0005, borrow=0.005,
             k_sl=2.0, k_tp=4.0, seed=0, rand=None, capital=10000.0):
    rng = np.random.default_rng(seed); o, h, l, c, a = (A[k] for k in "ohlca"); T, K = c.shape
    t0 = cal.searchsorted(pd.Timestamp(start)); t1 = T - 1 if end is None else cal.searchsorted(pd.Timestamp(end), "right") - 1
    cash = capital; pos = {}; pend = {}; eq = np.full(T, np.nan); trades = []; lastc = np.full(K, np.nan); bor = borrow / 252
    expo = np.zeros((T, 2))
    def close(j, t, px, why):
        nonlocal cash
        P = pos.pop(j); q = P["q"]; cash += q * px - abs(q) * px * commission
        trades.append(dict(j=j, side=P["side"], entry_t=P["t"], exit_t=t, why=why,
                           ret=P["side"] * (px - P["epx"]) / P["epx"] - 2 * commission))
    for t in range(t0, t1 + 1):
        v = ~np.isnan(c[t]); lastc[v] = c[t][v]
        for j, (side, qty) in list(pend.items()):
            del pend[j]
            if not v[j]: continue
            px = o[t, j] * (1 + side * slip); q = side * qty; cash -= q * px + abs(q) * px * commission
            pos[j] = dict(side=side, q=q, epx=px, t=t, armed=None)
        for j in list(pos):
            P = pos[j]
            if not v[j] or P["armed"] is None or P["t"] == t: continue
            sl, tp = P["armed"]; s = P["side"]
            if s > 0:
                if o[t, j] <= sl: close(j, t, o[t, j] * (1 - slip), "stop")
                elif o[t, j] >= tp: close(j, t, o[t, j], "target")
                else:
                    hs, ht = l[t, j] <= sl, h[t, j] >= tp
                    if hs and ht: close(j, t, tp, "target") if (h[t, j] - o[t, j]) < (o[t, j] - l[t, j]) else close(j, t, sl * (1 - slip), "stop")
                    elif hs: close(j, t, sl * (1 - slip), "stop")
                    elif ht: close(j, t, tp, "target")
            else:
                if o[t, j] >= sl: close(j, t, o[t, j] * (1 + slip), "stop")
                elif o[t, j] <= tp: close(j, t, o[t, j], "target")
                else:
                    hs, ht = h[t, j] >= sl, l[t, j] <= tp
                    if hs and ht: close(j, t, tp, "target") if (o[t, j] - l[t, j]) < (h[t, j] - o[t, j]) else close(j, t, sl * (1 + slip), "stop")
                    elif hs: close(j, t, sl * (1 + slip), "stop")
                    elif ht: close(j, t, tp, "target")
        for j, P in pos.items():
            if P["q"] < 0: cash -= abs(P["q"]) * lastc[j] * bor
        e = cash + sum(P["q"] * lastc[j] for j, P in pos.items()); eq[t] = e
        for j, P in pos.items():
            expo[t, 0 if P["q"] > 0 else 1] += abs(P["q"]) * lastc[j] / e
        for j in list(pos):
            if last[j] <= t: close(j, t, lastc[j], "fine dati"); continue
            P = pos[j]
            if v[j] and not np.isnan(a[t, j]): P["armed"] = (P["epx"] - P["side"] * k_sl * a[t, j], P["epx"] + P["side"] * k_tp * a[t, j])
        free = N - len(pos) - len(pend)
        if free > 0 and t < t1:
            if rand is None:
                Lc = A["L"][t] if "L" in sides else np.zeros(K, bool); Sc = A["S"][t] if "S" in sides else np.zeros(K, bool)
            else:
                Lc = A["eL"][t] & (rng.random(K) < rand[0]) if "L" in sides else np.zeros(K, bool)
                Sc = A["eS"][t] & (rng.random(K) < rand[1]) if "S" in sides else np.zeros(K, bool)
            cand = [(j, 1) for j in np.flatnonzero(Lc)] + [(j, -1) for j in np.flatnonzero(Sc)]
            cand = [x for x in cand if x[0] not in pos and x[0] not in pend and last[x[0]] > t and v[x[0]]]
            rng.shuffle(cand)
            for j, s in cand[:free]: pend[j] = (s, e / N / c[t, j])
    for j in list(pos): close(j, t1, lastc[j], "fine test")
    E = pd.Series(eq, index=cal).iloc[t0:t1 + 1].ffill()
    return E, pd.DataFrame(trades), pd.DataFrame(expo, index=cal, columns=["long", "short"]).iloc[t0:t1 + 1]

if __name__ == "__main__":
    spy = load("/tmp/bt/data/SPY.json"); cal = spy.index[spy.index >= "1999-01-01"]
    names, A, last, rep = prepare(cal)
    print({k: (v if isinstance(v, int) else len(v)) for k, v in rep.items()})
    pickle.dump((names, A, last, cal), open("/tmp/sp/macd_prep.pkl", "wb"))
