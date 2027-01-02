"""Controlli del motore su dati finti e sul ricalcolo indipendente. Uso: python prova_motore.py"""
import numpy as np, pandas as pd
from motore import *
def finti(T=1500, K=40, seed=1, mu=.0004):
    g = np.random.default_rng(seed); c = 100 * np.exp(np.cumsum(g.normal(mu, .015, (T, K)), 0))
    o = np.vstack([c[:1], c[:-1]]) * np.exp(g.normal(0, .004, (T, K))); h = np.maximum(o, c) * (1 + abs(g.normal(0, .005, (T, K)))); l = np.minimum(o, c) * (1 - abs(g.normal(0, .005, (T, K))))
    return o, h, l, c
def tutto(o, h, l, c, p=P0):
    M = np.ones_like(c, bool); ef, es = ema(c, p["fast"]), ema(c, p["slow"]); R, A = rsi_atr(h, l, c, p["rsi"], p["atr"])
    S, B, x = segnali(o, l, c, M, ef, es, R, A, p["soglia"], p["finestra"], p["tol"]); return ef, es, R, A, S, B
o, h, l, c = finti(); ef, es, R, A, S, B = tutto(o, h, l, c)
# 1 look-ahead: tagliando il futuro, i segnali passati non cambiano
S2 = tutto(o[:900], h[:900], l[:900], c[:900])[4]; assert (S2 == S[:900]).all() and S.sum() > 50; print("1 niente look-ahead nei segnali: ok,", S.sum(), "segnali")
# 2 ricalcolo indipendente in pandas di indicatori e segnali
n = 0
for j in range(40):
    C, O, H, L = (pd.Series(x[:, j]) for x in (c, o, h, l)); d = C.diff(); W = lambda s, k: s.ewm(alpha=1 / k, adjust=False).mean()
    rs = 100 - 100 / (1 + W(d.clip(lower=0).iloc[1:], 14) / W((-d).clip(lower=0).iloc[1:], 14)).reindex(C.index)
    e50, e200 = C.ewm(span=50, adjust=False).mean(), C.ewm(span=200, adjust=False).mean()
    at = W(pd.concat([H - L, (H - C.shift()).abs(), (L - C.shift()).abs()], axis=1).max(axis=1), 14)
    s = (C > e200) & (e50 > e200) & (C > O) & (rs > 50) & (rs.shift() <= 50) & ((L <= e50 + .5 * at).rolling(10).max() == 1)
    n += (s.to_numpy()[1200:] != S[1200:, j]).sum()
print("2 segnali diversi da pandas dopo il riscaldamento:", n, "su", S[1200:].sum()); assert n <= 2
# 3 esiti rifatti con un ciclo ingenuo
G, W_, X = esiti(o, h, l, c, B, A, es, 2., 2., 0, True, False); g = np.random.default_rng(0); idx = np.argwhere(S); 
for t, j in idx[g.permutation(len(idx))[:200]]:
    if t + 1 >= len(c): continue
    e = o[t + 1, j]; r = 2 * A[t, j]; res = (c[-1, j] - e) / r
    for s in range(t + 1, len(c)):
        if s > t + 1 and (o[s, j] <= e - r or o[s, j] >= e + 2 * r): res = (o[s, j] - e) / r; break
        if l[s, j] <= e - r: res = -1; break
        if h[s, j] >= e + 2 * r: res = 2; break
    assert abs(res - G[t, j]) < 1e-9
print("3 esiti uguali al ricalcolo su 200 operazioni: ok")
# 4 portafoglio: un solo titolo, senza costi, il guadagno torna con gli esiti
S1 = np.zeros_like(S); t, j = [x for x in idx if x[0] < 1000][5]; S1[t, j] = True; z = np.zeros(len(c)); u = np.full(40, len(c) - 1)
eq, ex, tr, _ = portafoglio(o, h, l, c, S1, A, es, u, 0, len(c) - 1, 0, 10, .01, 1., 0., 2., 2., 0, True, False, np.zeros((1, 1)), 0, z, np.ones(len(c), bool))
print("4 portafoglio: guadagno %.5f atteso %.5f" % (eq[-1] - 1, .01 * G[t, j])); assert abs(eq[-1] - 1 - .01 * G[t, j]) < 1e-9
# 5 vantaggio inserito apposta: dopo ogni segnale il titolo sale di piu'
c2, o2, h2, l2 = (x.copy() for x in (c, o, h, l))
for t, j in idx:
    f = np.ones(len(c)); f[t + 1:] = np.exp(np.minimum(np.arange(1, len(c) - t), 10) * .002)
    for x in (c2, o2, h2, l2): x[:, j] *= f
ef, es, R, A, S_, B_ = tutto(o2, h2, l2, c2); g1 = esiti(o2, h2, l2, c2, B_ | S, A, es, 2., 2., 0, True, False)[0]
print("5 R medio segnali: senza vantaggio %.3f, con vantaggio inserito %.3f" % (np.nanmean(G[S]), np.nanmean(g1[S])))
