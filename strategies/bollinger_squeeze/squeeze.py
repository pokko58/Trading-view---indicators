"""Bollinger Squeeze a 15 minuti, regole in REGOLE.md. Uso: python3 squeeze.py CARTELLA_DATI CARTELLA_RISULTATI"""
import sys, json, itertools, pathlib
import numpy as np, pandas as pd
from numba import njit
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

DATI, OUT = map(pathlib.Path, sys.argv[1:3])
MERCATI = {  # inizio, fine In-Sample, costi a/r (ottimistico, base, stress)
    "BTC": ("BTCUSDT", "2018-01-01", "2024-04-01", (4e-4, 6e-4, 14e-4)),
    "ETH": ("ETHUSDT", "2018-01-01", "2024-04-01", (4e-4, 6e-4, 14e-4)),
    "EUR": ("EURUSDT", "2020-01-03", "2025-01-01", (.3e-4, 1e-4, 3e-4)),
    "ORO": ("PAXGUSDT", "2020-09-01", "2025-01-01", (1e-4, 2e-4, 5e-4))}
CENTRALE = (20, 2.0, 120, 10, .01, 0.0, 0)
GRIGLIA = [(10, 20, 50), (1.5, 2.0, 2.5, 3.0), (50, 120, 300), (1, 5, 10, 20), (.005, .01, .02, .05), (0.0, .01, .03), (0, 1)]
ANNO = np.timedelta64(365, "D")


def carica(m):
    f, a, b, _ = MERCATI[m]
    d = pd.read_pickle(DATI / f"{f}.pkl")[a:b]
    d = d[d.index < b]  # l'Out-of-Sample non viene mai caricato
    if m in ("EUR", "ORO"):
        h = d.index.dayofweek * 24 + d.index.hour
        d = d[(h < 4 * 24 + 22) | (h >= 6 * 24 + 22)]
    return d


def indicatori(c, P, L):
    s = pd.Series(c); ma = s.rolling(P).mean().values; sd = s.rolling(P).std(ddof=0).values
    bw = sd / ma
    sq = bw <= pd.Series(bw).rolling(L).min().values * (1 + 1e-12)
    ult = np.where(sq, np.arange(len(c)), -1)
    return ma, sd, np.maximum.accumulate(ult)


@njit(cache=False)
def simula(o, h, l, c, ma, sd, ult, K, W, S, T, usc, modo, segni):
    """modo 0 normale, 1 direzione da 'segni' (caso), 2 direzione inversa."""
    n = len(c); I = np.empty(n, np.int64); U = np.empty(n, np.int64); G = np.empty(n); V = np.empty(n, np.int64)
    k = 0; pos = 0; ing = 0.0; ie = 0; usato = -1; esci = False; entra = 0
    for i in range(1, n):
        if pos != 0 and esci:
            G[k] = pos * (o[i] / ing - 1); I[k] = ie; U[k] = i; V[k] = pos; k += 1; pos = 0
        esci = False
        if pos == 0 and entra != 0:
            pos = entra; ing = o[i]; ie = i
        entra = 0
        if pos != 0:
            st = ing * (1 - pos * S); tp = ing * (1 + pos * T); x = 0.0
            if pos * (o[i] - st) <= 0: x = o[i]
            elif (l[i] <= st if pos > 0 else h[i] >= st): x = st
            elif T > 0 and pos * (o[i] - tp) >= 0: x = o[i]
            elif T > 0 and (h[i] >= tp if pos > 0 else l[i] <= tp): x = tp
            if x > 0:
                G[k] = pos * (x / ing - 1); I[k] = ie; U[k] = i; V[k] = pos; k += 1; pos = 0
        if np.isnan(sd[i]): continue
        if pos != 0:
            lim = ma[i] - (pos * K * sd[i] if usc == 1 else 0.0)
            # nelle versioni a caso/inverse la media sta dalla parte "sbagliata": si esce solo dopo averla attraversata
            if modo == 0 or i > ie:
                esci = pos * (c[i] - lim) < 0
        if (pos == 0 or esci) and ult[i] > usato and i - ult[i] <= W:
            d = 1 if c[i] > ma[i] + K * sd[i] else (-1 if c[i] < ma[i] - K * sd[i] else 0)
            if d != 0:
                usato = ult[i]; entra = d
                if modo == 1: entra = segni[i]
                elif modo == 2: entra = -d
    return I[:k], U[:k], G[:k], V[:k]


@njit
def uscita_fissa(o, I, dirz, durata):
    r = np.empty(len(I)); n = len(o)
    for j in range(len(I)):
        r[j] = dirz[j] * (o[min(n - 1, I[j] + durata)] / o[I[j]] - 1)
    return r


class Mercato:
    def __init__(s, m):
        d = carica(m); s.m = m; s.t = d.index.values; s.costi = MERCATI[m][3]
        s.o, s.h, s.l, s.c = (d[x].values for x in ("open", "high", "low", "close")); s.cache = {}
        s.anni = (s.t[-1] - s.t[0]) / ANNO

    def trade(s, p, modo=0, segni=None):
        P, K, L, W, S, T, u = p
        if (P, L) not in s.cache: s.cache[P, L] = indicatori(s.c, P, L)
        if segni is None: segni = np.ones(1, np.int64)
        return simula(s.o, s.h, s.l, s.c, *s.cache[P, L], K, W, S, T, u, modo, segni)


def conto(g, costo, S):
    """Rendimento sul conto per trade: posizione = 1% / stop, massimo 10x."""
    return min(.01 / S, 10) * (g - costo)


def riassunto(r, t, anni, netto):
    eq = np.cumprod(1 + r); cagr = eq[-1] ** (1 / anni) - 1
    dd = (eq / np.maximum.accumulate(np.r_[1, eq])[1:] - 1).min()
    g = pd.Series(eq, index=pd.DatetimeIndex(t)).resample("D").last().ffill().pct_change().dropna()
    giu = np.sqrt((g.clip(upper=0) ** 2).mean() * 365)
    w, p = netto[netto > 0], netto[netto <= 0]
    ser = lunga = 0
    for x in netto:
        ser = ser + 1 if x <= 0 else 0; lunga = max(lunga, ser)
    return dict(trade=len(r), cagr=cagr, totale=eq[-1] - 1, dd=dd, sharpe=g.mean() / g.std() * 365 ** .5, sortino=g.mean() * 365 / giu,
                win=len(w) / len(r), vincita=w.mean(), perdita=p.mean(), pf=w.sum() / -p.sum(), perdite_di_fila=lunga)


def t_sett(val, t):
    w = pd.Series(val, index=pd.DatetimeIndex(t)).groupby(pd.Grouper(freq="W")).agg(["sum", "count"])
    w = w[w["count"] > 0]; m = val.mean(); e = w["sum"] - m * w["count"]
    return m / (np.sqrt((e ** 2).sum()) / len(val))


def unito(M, p, cs=1, modo=0, segni=None):
    v, t, pm = [], [], {}
    for m, x in M.items():
        I, U, g, V = x.trade(p, modo, None if segni is None else segni[m])
        n = g - (0 if cs is None else x.costi[cs]); v.append(n); t.append(x.t[I]); pm[m] = n.mean() if len(n) else np.nan
    return np.concatenate(v), np.concatenate(t), pm


def griglia(m):
    """Tutte le combinazioni su un mercato, piu' il controllo sul massimo: quanto sale il t migliore se la direzione e' a caso."""
    x = Mercato(m); righe, ann = [], {}
    for p in itertools.product(*GRIGLIA):
        I, U, g, V = x.trade(p)
        if not len(g): continue
        r = np.maximum(conto(g, x.costi[1], p[4]), -.999)
        righe.append((*p, m, len(g), g.mean() * 1e4, *[(g.mean() - q) * 1e4 for q in x.costi], t_sett(g - x.costi[1], x.t[I]) if len(g) > 2 else 0, np.exp(np.log1p(r).sum() / x.anni) - 1))
        ann[p] = pd.Series(np.log1p(r)).groupby(pd.DatetimeIndex(x.t[U]).year.values).sum()
    rng = np.random.default_rng(7); sett = ((x.t - x.t[0]) / np.timedelta64(7, "D")).astype(int)
    def tmax(modo, segni):
        b = -9
        for P, K, L, W, u in itertools.product(*GRIGLIA[:4], (0, 1)):
            I, U, g, V = x.trade((P, K, L, W, .01, 0.0, u), modo, segni)
            if len(g) >= 100:
                e = np.bincount(sett[I], g - g.mean()); b = max(b, g.sum() / np.sqrt((e ** 2).sum()))
        return b
    return righe, ann, (tmax(0, None), [tmax(1, rng.choice(np.array([-1, 1]), len(x.c))) for _ in range(60)])


if __name__ == "__main__":
    M = {m: Mercato(m) for m in MERCATI}; R = {}; bp = lambda x: round(float(x) * 1e4, 2)
    print("== CENTRALE, In-Sample")
    for m, x in M.items():
        I, U, g, V = x.trade(CENTRALE); R[m] = {"lordo_bp": bp(g.mean()), "t_lordo": t_sett(g, x.t[I]), "long_bp": bp(g[V > 0].mean()), "short_bp": bp(g[V < 0].mean()), "durata_ore": float(np.mean((x.t[U] - x.t[I]) / np.timedelta64(1, "h"))), "trade_anno": len(g) / x.anni}
        for i, n in enumerate(("lordo", "ottimistico", "base", "stress")):
            k = 0 if i == 0 else x.costi[i - 1]
            R[m][n] = riassunto(conto(g, k, CENTRALE[4]), x.t[U], x.anni, g - k)
        r = conto(g, x.costi[1], .01); R[m]["anni"] = {int(a): float(np.prod(1 + b) - 1) for a, b in pd.Series(r, index=pd.DatetimeIndex(x.t[U])).groupby(lambda q: q.year)}
        print(m, json.dumps(R[m], default=float))
    print("== CRITERI")
    for cs, n in ((None, "lordo"), (0, "ottimistico"), (1, "base"), (2, "stress")):
        v, t, pm = unito(M, CENTRALE, cs); print(n, "medio bp", bp(v.mean()), "t", round(t_sett(v, t), 2), {a: bp(b) for a, b in pm.items()}, "n", len(v))
        if cs == 1:
            for m in M: pass
            meta = []
            for q in (0, 1):
                z = []
                for m, x in M.items():
                    I, U, g, V = x.trade(CENTRALE); mid = x.t[0] + (x.t[-1] - x.t[0]) / 2
                    z.append((g - x.costi[1])[(x.t[I] >= mid) == bool(q)])
                meta.append(bp(np.concatenate(z).mean()))
            print("meta'", meta)
    v0, _, _ = unito(M, CENTRALE, None); rng = np.random.default_rng(1)
    caso = [unito(M, CENTRALE, None, 1, {m: rng.choice(np.array([-1, 1]), len(x.c)) for m, x in M.items()})[0].mean() for _ in range(200)]
    print("direzione a caso lordo bp: 5/50/95", [bp(q) for q in np.percentile(caso, [5, 50, 95])], "strategia", bp(v0.mean()), "percentile", np.mean(np.array(caso) < v0.mean()))
    print("inversa lordo bp", bp(unito(M, CENTRALE, None, 2)[0].mean()))
    print("== dopo N barre dall'ingresso, direzione della rottura, lordo bp (t)")
    for dur in (1, 4, 16, 32, 96):
        v, t = [], []
        for x in M.values():
            I, U, g, V = x.trade(CENTRALE); v.append(uscita_fissa(x.o, I, V, dur)); t.append(x.t[I])
        v, t = map(np.concatenate, (v, t)); print(dur, bp(v.mean()), round(t_sett(v, t), 2))
    print("== VICINE (un parametro alla volta), base bp"); ok = []
    for j, vals in enumerate(GRIGLIA):
        for a in vals:
            if a == CENTRALE[j]: continue
            p = CENTRALE[:j] + (a,) + CENTRALE[j + 1:]; v, t, _ = unito(M, p); ok.append(v.mean() > 0); print("PKLWSTu"[j], a, bp(v.mean()), "t", round(t_sett(v, t), 2), "n", len(v))
    print("positive", sum(ok), "su", len(ok))
    print("== GRIGLIA (combinazioni con almeno 100 trade; P 10 con K 3 non scatta quasi mai)"); righe, annuali, caso_max = [], {}, {}
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as ex:
        for m, (a, b, c) in zip(M, ex.map(griglia, M)): righe += a; annuali[m] = b; caso_max[m] = c
    G = pd.DataFrame(righe, columns=["P", "K", "L", "W", "S", "T", "uscita", "mercato", "n", "lordo", "ottim", "base", "stress", "t_base", "cagr_base"])
    G.round(3).to_csv(OUT / "griglia_IS.csv", index=False)
    G = G[G.n >= 100]
    for m, q in G.groupby("mercato"):
        vero, caso = caso_max[m]
        print(m, "t lordo massimo su 288 combinazioni: %.2f; con direzione a caso, 95%% dei massimi sotto %.2f; quota dei casi sotto il vero %.2f" % (vero, np.percentile(caso, 95), np.mean(np.array(caso) < vero)))
        b = q.loc[q.t_base.idxmax()]
        print(m, "positive: lordo %.0f%% ottim %.0f%% base %.0f%% stress %.0f%%" % tuple(100 * (q[z] > 0).mean() for z in ("lordo", "ottim", "base", "stress")), "| lordo mediano %.2f" % q.lordo.median(), "| miglior t base:", b.to_dict())
    Q = G.groupby(["P", "K", "L", "W", "S", "T", "uscita"]); u = Q.agg(pos=("base", lambda z: (z > 0).sum()), cagr=("cagr_base", "mean")); print("positive in 4/4 mercati", (u.pos == 4).sum(), "3+/4", (u.pos >= 3).sum(), "| CAGR medio dei 4 conti: max", u.cagr.max(), u.cagr.idxmax(), "quota >10%:", (u.cagr > .1).mean())
    print("== WALK-FORWARD In-Sample (2 anni -> 1)")
    for m in M:
        A = pd.DataFrame(annuali[m]).T.fillna(0); f = []
        for y in sorted(A.columns)[2:]:
            s = A[y - 1] + A[y - 2]; b = s.idxmax(); f.append((int(y), "scelta: anni prima %+.0f%%" % (100 * np.expm1(s[b])), "anno dopo %+.1f%%" % (100 * np.expm1(A.loc[b, y]))))
        print(m, f)
    print("== FINESTRE come il test di Vembit (base, conto 1%)")
    for m, x in M.items():
        I, U, g, V = x.trade(CENTRALE); s = pd.Series(np.log1p(conto(g, x.costi[1], .01)), index=pd.DatetimeIndex(x.t[U])).resample("D").sum()
        print(m, {d: round(float((s.rolling(d).sum().dropna() > 0).mean()), 2) for d in (7, 30, 90)})
    print("== COMBINAZIONE LENTA vista dopo (P 50, K 1.5, L 300, W 10, S 1%, T 0, uscita B), base, per anno: bp medi (trade)")
    for m, x in M.items():
        I, U, g, V = x.trade((50, 1.5, 300, 10, .01, 0.0, 1)); z = pd.Series((g - x.costi[1]) * 1e4, index=pd.DatetimeIndex(x.t[I]))
        print(m, {int(a): (round(float(b.mean()), 1), len(b)) for a, b in z.groupby(z.index.year)}, "long", round(float(z[V > 0].mean()), 1), "short", round(float(z[V < 0].mean()), 1), "senza i 10 migliori", round(float(z.sort_values()[:-10].mean()), 1))
    json.dump(R, open(OUT / "centrale_IS.json", "w"), indent=1, default=float)
