"""Controlli aggiuntivi sull'In-Sample (non cambiano il criterio). Uso: python3 extra.py CARTELLA_DATI"""
import sys

import numpy as np
import pandas as pd

import cripto_trend as m

f = sys.argv[1]
d = m.Dati(*m.carica(f))
da, a = m.INIZIO, m.FINE_IS
W = d.pesi(m.BASE)
v, _, _ = m.simula(d, W, m.BASE, da, a)
# ricalcolo indipendente: pesi di domenica x rendimento da lunedi' a lunedi', costo sulla differenza dei pesi
w = pd.DataFrame(W, d.giorni, d.nomi)["2017-12-31":"2024-03-24"].iloc[::7]
apre = d.o.ffill()
r = pd.DataFrame(apre.reindex(w.index + pd.Timedelta(days=8)).values / apre.reindex(w.index + pd.Timedelta(days=1)).values - 1, w.index, d.nomi)
netto = (w * r.fillna(0)).sum(axis=1) - w.diff().abs().sum(axis=1).fillna(0) * .003
print("ricalcolo indipendente, CAGR %.3f contro motore %.3f" % ((1 + netto).prod() ** (52.18 / len(netto)) - 1, v.iloc[-1] ** (365.25 / len(v)) - 1))
spy, tb, world = m.yahoo("SPY", f), m.yahoo("%5EIRX", f), m.yahoo("URTH", f)
wd = (world / world["2017-12-31"])[da:a]
rf = tb.reindex(wd.index).ffill() / 5200
print("MSCI World", {k: round(x, 3) for k, x in m.misure(wd, rf).items()})
R = m.settimane(v, 1.)
pan, _, ap = m.simula(d, d.pesi(m.BASE, True), m.BASE, da, a)
btc = d.c["BTC"][da:a] / d.c["BTC"]["2017-12-31"]
X = pd.concat([m.settimane(pan, 1.), m.settimane(btc, 1.)], axis=1).sub(rf.reindex(R.index), axis=0)
print("alfa se la liquidita' ferma (87%%) rendesse il T-bill: %.3f t %.2f" % m.alfa(R - rf.reindex(R.index) * .132, X)[:2])
sp = m.settimane((spy / spy["2017-12-31"])[da:a], 1.)
print("correlazione con SPY %.2f, con BTC %.2f" % (R.corr(sp), R.corr(m.settimane(btc, 1.))))
g = np.random.default_rng(1)
n, B, N = 260, 8, 10000
i = (g.integers(0, len(R), (N, n // B + 1))[:, :, None] + np.arange(B)).reshape(N, -1)[:, :n] % len(R)
for nome, x in (("strategia", R.values), ("SPY", sp.values)):
    e = np.cumprod(1 + x[i], 1)
    calo = (e / np.maximum.accumulate(np.c_[np.ones(N), e], 1)[:, 1:] - 1).min(1)
    print(nome, "5 anni x10.000: 5/50/95 pct", np.quantile(e[:, -1], [.05, .5, .95]).round(2), "perdita %.3f raddoppio %.3f" % ((e[:, -1] < 1).mean(), (e[:, -1] >= 2).mean()),
          "calo mediano %.2f, 5%% peggiore %.2f, sotto -50%% %.4f" % (np.median(calo), np.quantile(calo, .05), (calo < -.5).mean()))
