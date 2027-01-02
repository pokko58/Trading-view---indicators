"""EMA 50/200 + RSI + ATR: stop/target controllati in chiusura, uscita all'apertura dopo. Nostro simulatore contro Vibe-Trading."""
import time; from comune import *; import motore as mt
ef, es = mt.ema(C, 50), mt.ema(C, 200); R, A = mt.rsi_atr(H, L, C, 14, 14); S, B, _ = mt.segnali(O, L, C, M, ef, es, R, A, 50., 10, .5)
def pesi(seed, a, b, N=10):
    g = np.random.default_rng(seed); W = np.zeros((T, K)); st = {}
    for t in range(a, b):
        for j in list(st):
            e = st[j]
            if t == e[3] + 1: e[1] = O[t, j] - e[0] * 2; e[2] = O[t, j] + e[0] * 4
            if np.isnan(C[t, j]): continue
            if C[t, j] <= e[1] or C[t, j] >= e[2]: del st[j]
        ca = [j for j in np.flatnonzero(S[t]) if j not in st and W[t - 1, j] == 0 and t + 1 < T and not np.isnan(O[t + 1, j])]; g.shuffle(ca)
        for j in ca[:N - len(st)]: st[j] = [A[t, j], 0, 0, t, min(.01 * C[t, j] / (2 * A[t, j]), .2)]
        for j, e in st.items(): W[t, j] = e[4]
    return W
f = lambda m: {k: round(float(m[k]), 3) for k in ("cagr", "sharpe", "mdd")}
import logging; logging.disable(50); k = int(sys.argv[1]); n, a, b = (("2000-2018", a0, aIS), ("2019-2026", aIS, T))[int(sys.argv[2])]
if k < 0:
    ms = [metr(simula(pesi(s, a, b), O, C, a, b, 1e4, .001, 0.)[0], a, b, 1e4) for s in range(20)]; print(n, "nostro media 20 semi", {k: round(float(np.mean([m[k] for m in ms])), 3) for k in ("cagr", "sharpe", "mdd")}, "cagr min/max", round(min(m["cagr"] for m in ms), 3), round(max(m["cagr"] for m in ms), 3))
else:
    W = pesi(k, a, b); e, x, tr = simula(W, O, C, a, b, 1e4, .001, 0.); t0 = time.time(); m, ev, tv, _ = vibe(W, a, b, 1e4, .001, 0., False)
    print(n, "seme", k, "nostro", f(metr(e, a, b, 1e4)), len(tr), "| vibe", f(metr(ev, a, b, 1e4)), len(tv), "suoi", m["annual_return"], m["sharpe"], m["max_drawdown"], round(time.time() - t0), "s")
