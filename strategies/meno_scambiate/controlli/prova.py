"""Dati finti: 700 titoli, 15% spariti (crollo prima). Uso: prova.py seme vantaggio_annuo"""
import sys, time, numpy as np, pandas as pd; sys.path[:0] = [".", ".."]
from AlgorithmImports import N, timedelta; import meno_scambiate_quantconnect as Q
seme, van = int(sys.argv[1]), float(sys.argv[2]); g = np.random.default_rng(seme); K = 700; Q.N_CASO = 200
a = Q.MenoScambiate(); a.initialize(); gg = pd.bdate_range(a.inizio - a.caldo, a.fine); T = len(gg)
dim = np.exp(g.normal(0, 1, K)); dv = 2e7 * dim * np.exp(g.normal(0, .8, K)); mk = g.normal(.0003, .01, T); be = g.normal(1, .2, K)
illi = pd.Series(1 / dv).rank(pct=True).to_numpy(); R = mk[:, None] * be + g.normal(0, .02, (T, K)) + van / 252 * (illi > .8); V = dv * np.exp(g.normal(0, .4, (T, K)))
morte = np.where(g.random(K) < .15, g.integers(600, T, K), T + 1)
for j in np.flatnonzero(morte <= T): R[morte[j] - 20:morte[j], j] -= .05
P = 30 * np.cumprod(1 + R, 0); scala = np.ones(K); t0 = time.time(); segnali = []; orig = a.revisione
def spia(ieri, visti):
    orig(ieri, visti); 
    if a.attesa: segnali.append((a.t, a.attesa[1]))
a.revisione = spia
for t, d in enumerate(gg):
    a.t = t; a.time = d + timedelta(days=1); a.is_warming_up = a.time < a.inizio
    vivi = np.flatnonzero(t < morte)
    a.f([N(symbol=j, dollar_volume=V[t, j], price=P[t, j], price_factor=1., split_factor=1., has_fundamental_data=True, company_reference=N(country_id="USA"), market_cap=dim[j] * 1e9 * P[t, j] / 30, asset_classification=N(morningstar_sector_code=int(j % 11))) for j in vivi])
    a.on_data(N(bars={"SPY": N(time=d, close=float(100 * np.prod(1 + mk[:t + 1])))}))
a.on_end_of_algorithm(); print("\n".join(a.righe)); print(f"[{time.time() - t0:.0f}s, caratteri {a.usati}]")
# ricalcolo indipendente della misura e del gruppo in una revisione
t, pr = segnali[100]; inv = {s.i: k for k, s in a.stati.items()}; ok = True
for u, (idx, cor, lun, se, cap) in pr.items():
    col = np.array([inv[i] for i in idx]); m = (np.abs(R) / V)[t - 20:t + 1, col].mean(0); ok &= np.allclose(m, cor); m2 = (np.abs(R) / V)[t - 62:t + 1, col].mean(0); ok &= np.allclose(m2, lun); ok &= (morte[col] > t).all() and (len(idx) <= 500 or u == "TUTTE")
print("misura ricalcolata uguale:", bool(ok)); morti = [s for k, s in a.stati.items() if morte[k] <= T - 25]; print("spariti attesi", len(morti), "chiusi", sum(s.chiuso for s in morti))
