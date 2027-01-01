"""Ricalcolo indipendente (conto esatto: quantita' fissa per trade, capitale reinvestito) e Out-of-Sample. Uso: verifica.py DATI [OOS]"""
import sys, pathlib
import numpy as np, pandas as pd
P = pathlib.Path(sys.argv[1]); OOS = len(sys.argv) > 2
A, B = ("2024-04-01", "2026-12-01") if OOS else ("2018-01-01", "2024-04-01")
H = {}
for m in ("BTC", "ETH"):
    d = pd.read_pickle(P / f"{m}USDT.pkl"); d = d[d.index < B]
    d = d.groupby(d.index.floor("4h")).agg(o=("open", "first"), l=("low", "min"), h=("high", "max"), c=("close", "last"))
    d["su"] = d.c > d.h.shift(1).rolling(120).max(); d["giu"] = d.c < d.l.shift(1).rolling(60).min(); H[m] = d[d.index >= A]
idx = H["BTC"].index.intersection(H["ETH"].index)
def gira(rischio, costo=6e-4, giorno=0.):
    cassa = 1e4; q = dict.fromkeys(H, 0.); pi = {}; ti = {}; TR = []; eq = []; ordine = dict.fromkeys(H)
    righe = {m: H[m].loc[idx].to_dict("records") for m in H}; pu = {m: righe[m][0]["o"] for m in H}
    for i, t in enumerate(idx):
        def chiudi(m, x):
            global_c = q[m] * (x - pi[m]) - q[m] * pi[m] * (costo + giorno * (t - ti[m]).total_seconds() / 86400)
            TR.append((m, ti[m], t, x / pi[m] - 1, costo + giorno * (t - ti[m]).total_seconds() / 86400)); q[m] = 0.; return global_c
        for m in H:
            b = righe[m][i]
            if ordine[m] == "esci" and q[m]: cassa += chiudi(m, b["o"])
        for m in H:
            b = righe[m][i]
            if ordine[m] == "entra" and not q[m]:
                cap = cassa + sum(q[k] * (righe[k][i]["o"] - pi[k]) for k in H if q[k]); q[m] = cap * rischio / .10 / b["o"]; pi[m] = b["o"]; ti[m] = t
            ordine[m] = None
            if q[m] and b["l"] <= pi[m] * .9: cassa += chiudi(m, min(b["o"], pi[m] * .9))
            if q[m]: ordine[m] = "esci" if b["giu"] else None
            elif b["su"]: ordine[m] = "entra"
        eq.append(cassa + sum(q[m] * (righe[m][i]["c"] - pi[m]) for m in H if q[m]))
    for m in H:
        if q[m]: TR.append((m, ti[m], t, righe[m][-1]["c"] / pi[m] - 1, costo + giorno * (t - ti[m]).total_seconds() / 86400))
    return pd.DataFrame(TR, columns=["m", "in", "out", "g", "k"]), pd.Series(eq, idx)
def mis(e, ini=1e4):
    e = e.resample("D").last(); r = e.pct_change(); r.iloc[0] = e.iloc[0] / ini - 1
    return dict(finale=round(e.iloc[-1]), cagr=round((e.iloc[-1] / ini) ** (365 / len(e)) - 1, 3), dd=round((e / e.cummax().clip(lower=ini) - 1).min(), 3), sharpe=round(r.mean() / r.std() * 365 ** .5, 2))
T, e = gira(.01); n = T.g - T.k
print("trade", len(T), "win %.2f" % (n > 0).mean(), "medio netto %.2f%%" % (100 * n.mean()), "senza i 5 migliori %.2f%%" % (100 * n.sort_values()[:-5].mean()), T.assign(n=n).groupby("m").n.agg(["size", "mean"]).round(4).to_dict())
print("t per mese", round(float(n.mean() * len(n) / np.sqrt((((n - n.mean()).groupby(T["in"].dt.to_period("M")).sum()) ** 2).sum())), 2))
for r in (.01, .02, .03): print("rischio", r, mis(gira(r)[1]), "| stress", mis(gira(r, 14e-4, 3e-4)[1]))
bh = sum(1e4 / 2 * H[m].c.loc[idx] / H[m].o.loc[idx[0]] for m in H); print("tenere fermo 50/50", mis(bh))
print("anni, rischio 1%", {k: round(100 * v, 1) for k, v in (lambda z: dict(zip(z.index.year, z / z.shift(fill_value=1e4) - 1)))(e.resample("YE").last()).items()})
dn = {m: np.zeros(len(idx)) for m in H}; rr = {m: H[m].c.loc[idx].pct_change().fillna(0).values for m in H}
for _, z in T.iterrows(): dn[z.m][(idx >= z["in"]) & (idx < z.out)] = 1
sh = lambda k: (lambda x: x.mean() / x.std())(sum(np.roll(dn[m], k) * rr[m] for m in H))
ca = [sh(int(j)) for j in np.random.default_rng(3).integers(200, len(idx) - 200, 500)]; print("percentile contro spostamenti a caso", np.mean(np.array(ca) < sh(0)))
g = e.resample("D").last(); print("finestre in guadagno", {d: round(float((g / g.shift(d) - 1).dropna().gt(0).mean()), 2) for d in (30, 90, 180)})
if OOS: print(T.assign(netto=(100 * n).round(1))[["m", "in", "out", "netto"]].to_string())
