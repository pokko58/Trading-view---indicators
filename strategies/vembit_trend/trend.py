"""Trend 20/10 giorni su BTC ed ETH, regole in REGOLE.md. Uso: python3 trend.py CARTELLA_DATI"""
import sys, pathlib
import numpy as np, pandas as pd
DATI = pathlib.Path(sys.argv[1]); FINE = "2024-04-01"
GREZZI = {}
for m, f in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT")):
    d = pd.read_pickle(DATI / f"{f}.pkl"); GREZZI[m] = d[(d.index >= "2017-08-17") & (d.index < FINE)]

def barre(m, tf):
    return GREZZI[m].resample(tf).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()

def simula(m, tf="4h", N=120, M=60, S=.10):
    d = barre(m, tf); hh = d.high.rolling(N).max().shift().values; ll = d.low.rolling(M).min().shift().values
    o, l, c = d.open.values, d.low.values, d.close.values; t = d.index; i0 = t.searchsorted(pd.Timestamp("2018-01-01"))
    R = []; r = np.zeros(len(d)); dentro = np.zeros(len(d)); pos = False  # r: variazione in frazione del valore d'ingresso, per barra
    entra = esci = False; ing = ie = prec = 0
    for i in range(i0, len(d)):
        if pos and esci:
            r[i] += (o[i] - prec) / ing; R.append((t[ie], t[i], o[i] / ing - 1)); pos = False
        elif not pos and entra:
            pos, ing, prec, ie = True, o[i], o[i], i
        entra = esci = False
        if pos:
            dentro[i] = 1; st = ing * (1 - S)
            if l[i] <= st:
                x = min(o[i], st); r[i] += (x - prec) / ing; R.append((t[ie], t[i], x / ing - 1)); pos = False
            else:
                r[i] += (c[i] - prec) / ing; prec = c[i]; esci = c[i] < ll[i]
        if not pos: entra = c[i] > hh[i]
    if pos: R.append((t[ie], t[-1], c[-1] / ing - 1))
    k = slice(i0, None)
    return pd.DataFrame(R, columns=["in", "out", "g"]), pd.Series(r[k], t[k]), pd.Series(dentro[k], t[k]), d.close.pct_change()[k]

def netti(T, a, g=0): return T.g - a - g * (T.out - T["in"]).dt.total_seconds() / 86400

def conto(par, risk=.01, a=6e-4, g=0):
    S = par.get("S", .10); tot = 0
    for m in GREZZI:
        T, r, dn, _ = simula(m, **par); x = r.copy()
        costo = pd.Series(0., x.index)
        for _, z in T.iterrows(): costo[z.out] += z.g - netti(pd.DataFrame([z]), a, g).iloc[0]
        tot = tot + ((x - costo) * risk / S).resample("D").sum()
    return tot

def mis(r):
    e = (1 + r).cumprod(); n = len(r) / 365
    return dict(cagr=e.iloc[-1] ** (1 / n) - 1, dd=(e / e.cummax().clip(lower=1) - 1).min(), sharpe=r.mean() / r.std() * 365 ** .5, sortino=r.mean() * 365 / np.sqrt((r.clip(upper=0) ** 2).mean() * 365), vol=r.std() * 365 ** .5)

def f(d): return {k: round(float(v), 3) for k, v in d.items()}

C = {}
tr = {m: simula(m, **C)[0] for m in GREZZI}; tutti = pd.concat([x.assign(m=m) for m, x in tr.items()]).sort_values("out")
n = netti(tutti, 6e-4); w = n.groupby(tutti["in"].dt.to_period("M")).agg(["sum", "count"]); e = w["sum"] - n.mean() * w["count"]
print("TRADE", len(n), "per anno", round(len(n) / 6.25, 1), "win %.2f" % (n > 0).mean(), "medio %.2f%%" % (100 * n.mean()), "vincita %.2f%%" % (100 * n[n > 0].mean()), "perdita %.2f%%" % (100 * n[n <= 0].mean()), "PF %.2f" % (n[n > 0].sum() / -n[n <= 0].sum()), "t (mesi) %.2f" % (n.mean() * len(n) / np.sqrt((e ** 2).sum())), "durata giorni %.1f" % ((tutti.out - tutti["in"]).dt.total_seconds().mean() / 86400))
s = k = 0
for x in n: s = s + 1 if x <= 0 else 0; k = max(k, s)
print("perdite di fila", k, "| senza i 5 migliori %.2f%%" % (100 * n.sort_values()[:-5].mean()), "| stop toccati %.2f" % (tutti.g <= -.0999).mean())
for m in tr: print(m, len(tr[m]), "medio %.2f%%" % (100 * netti(tr[m], 6e-4).mean()))
for a, b in (("2018", "2020"), ("2021", "2024")): q = n[(tutti["in"].dt.year >= int(a)) & (tutti["in"].dt.year <= int(b))]; print(a, b, len(q), "medio %.2f%%" % (100 * q.mean()))
print("ottimistico %.2f%% stress %.2f%%" % (100 * netti(tutti, 4e-4).mean(), 100 * netti(tutti, 14e-4, 3e-4).mean()))
bh = sum(simula(m)[3] for m in GREZZI).div(2); bhd = (1 + bh).resample("D").prod() - 1
print("TENERE FERMO 50/50", f(mis(bhd)))
for rk in (.01, .02, .03, .05): print("rischio", rk, f(mis(conto(C, rk))), "| stress", f(mis(conto(C, rk, 14e-4, 3e-4))))
base = conto(C); print("anni a rischio 1%", {int(a): round(float((1 + b).prod() - 1) * 100, 1) for a, b in base.groupby(base.index.year)})
# spostamento casuale dei periodi dentro/fuori, lordo; stesso calcolo per la vera
D = {m: simula(m)[2:] for m in GREZZI}; idx = D["BTC"][0].index.intersection(D["ETH"][0].index)
def sh(k):
    x = sum(np.roll(D[m][0].reindex(idx).values, k) * D[m][1].reindex(idx).fillna(0).values for m in D); return x.mean() / x.std()
rng = np.random.default_rng(3); ca = [sh(int(j)) for j in rng.integers(200, len(idx) - 200, 500)]; print("percentile contro spostamenti a caso", np.mean(np.array(ca) < sh(0)))
shb = mis(bhd)["sharpe"]; V = [dict(N=60), dict(N=180), dict(N=240), dict(M=30), dict(M=90), dict(M=120), dict(S=.05), dict(S=.15), dict(tf="1h", N=480, M=240), dict(tf="1D", N=20, M=10)]; ok = 0
for v in V:
    x = mis(conto(v)); g = np.mean(np.concatenate([netti(simula(m, **v)[0], 6e-4) for m in GREZZI])); y = g > 0 and x["sharpe"] > shb; ok += y; print(v, "medio %.2f%%" % (100 * g), "sharpe %.2f" % x["sharpe"], y)
print("varianti ok", ok)
for m in GREZZI: T = simula(m, tf="15min")[0]; print("stesse 120/60 candele ma a 15 min", m, len(T), "lordo %.3f%% netto %.3f%%" % (100 * T.g.mean(), 100 * netti(T, 6e-4).mean()))
for d in (30, 90, 180): print("finestre", d, "giorni in guadagno", round(float((base.rolling(d).sum().dropna() > 0).mean()), 2))
