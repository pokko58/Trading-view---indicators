"""Motore di backtest: indicatori, segnali, esiti di ogni possibile ingresso, portafoglio. Regole in REGOLE.md."""
import os, json, numpy as np, pandas as pd
from numba import njit

P0 = dict(fast=50, slow=200, rsi=14, soglia=50.0, atr=14, k=2.0, rr=2.0, finestra=10, tol=0.5)

# ticker oggi usati da un'altra societa' gia' quotata allora: controllati uno per uno sul nome (es. CCU era Clear Channel, oggi una birreria cilena)
ALTRA_SOCIETA = {"CCU", "EP", "CSR", "GIC", "SW"}

def load(path):
    r = json.load(open(path))["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    d = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close"]}, dtype=float)
    d["adj"] = r["indicators"]["adjclose"][0]["adjclose"]
    d.index = pd.to_datetime(np.array(r["timestamp"]) + r["meta"]["gmtoffset"], unit="s").normalize()
    d = d.dropna(); d = d[(d > 0).all(axis=1)]; d = d[~d.index.duplicated(keep="last")]
    f = d.adj / d.close
    d = d[["open", "high", "low", "close"]].mul(f, axis=0)
    d["high"] = d.max(axis=1); d["low"] = d.min(axis=1)
    return d

def carica(mem, px, cal):
    """Matrici T x K allineate al calendario SPY + appartenenza all'indice giorno per giorno."""
    m = pd.read_csv(mem, parse_dates=["start_date", "end_date"], keep_default_na=False, na_values={"end_date": [""]})
    T = len(cal); cols = []; names = []; M = []; rep = dict(intervalli=len(m), senza_prezzi=0, altro_titolo=0, usati=0)
    gg_tot = gg_ok = 0
    for t, g in m.groupby("ticker"):
        gi = [(max(cal.searchsorted(a), 0), T if pd.isna(b) else cal.searchsorted(b)) for a, b in zip(g.start_date, g.end_date)]
        i2000 = cal.searchsorted(pd.Timestamp("2000-01-01")); tot = sum(max(0, b - max(a, i2000)) for a, b in gi); gg_tot += tot
        f = os.path.join(px, t + ".json")
        if t in ALTRA_SOCIETA: rep["altro_titolo"] += len(g); continue
        if not os.path.exists(f): rep["senza_prezzi"] += len(g); continue
        d = load(f)
        if len(d) < 250: rep["senza_prezzi"] += len(g); continue
        al = np.zeros(T, bool); primo = cal.searchsorted(d.index[0])
        for a, b in gi:  # prezzi iniziati molto dopo l'ingresso nell'indice = ticker riusato da un'altra societa'
            if primo > a + 22: rep["altro_titolo"] += 1; continue
            al[a:b] = True; rep["usati"] += 1
        if not al.any(): continue
        x = d.reindex(cal).to_numpy(); al &= ~np.isnan(x[:, 3]); gg_ok += al[i2000:].sum()
        cols.append(x); M.append(al); names.append(t)
    X = np.stack(cols, 1); rep["copertura_giorni"] = float(gg_ok / gg_tot)
    return names, [X[:, :, i].copy() for i in range(4)], np.stack(M, 1), rep

@njit
def ema(c, n):
    """EMA con seme = media semplice dei primi n valori, salta i giorni senza prezzo."""
    T, K = c.shape; out = np.full((T, K), np.nan); a = 2 / (n + 1)
    for j in range(K):
        s = 0.0; k = 0; e = np.nan
        for t in range(T):
            x = c[t, j]
            if np.isnan(x): continue
            k += 1
            if k < n: s += x
            elif k == n: e = (s + x) / n
            else: e += a * (x - e)
            out[t, j] = e
    return out

@njit
def rsi_atr(h, l, c, nr, na):
    T, K = c.shape; R = np.full((T, K), np.nan); A = np.full((T, K), np.nan)
    for j in range(K):
        k = 0; u = d = tr = 0.0; p = np.nan
        for t in range(T):
            x = c[t, j]
            if np.isnan(x): continue
            if k > 0:
                up = max(x - p, 0.0); dn = max(p - x, 0.0); r = max(h[t, j] - l[t, j], abs(h[t, j] - p), abs(l[t, j] - p))
                if k <= nr: u += up / nr; d += dn / nr
                else: u += (up - u) / nr; d += (dn - d) / nr
                if k <= na: tr += r / na
                else: tr += (r - tr) / na
                if k >= nr: R[t, j] = 100 - 100 / (1 + u / d) if d > 0 else 100.0
                if k >= na: A[t, j] = tr
            p = x; k += 1
    return R, A

@njit
def segnali(o, l, c, M, ef, es, R, A, soglia, finestra, tol):
    """S = segnale; B = titolo in trend rialzista (base per il confronto); conta = candidati bloccati da RSI>75"""
    T, K = c.shape; S = np.zeros((T, K), np.bool_); B = np.zeros((T, K), np.bool_); blocc = 0
    for j in range(K):
        ult = -10**9; k = 0; rp = np.nan
        for t in range(T):
            if np.isnan(c[t, j]): continue
            k += 1
            if l[t, j] <= ef[t, j] + tol * A[t, j]: ult = k
            if M[t, j] and c[t, j] > es[t, j] and ef[t, j] > es[t, j] and A[t, j] > 0:
                B[t, j] = True
                if rp <= soglia and R[t, j] > soglia and c[t, j] > o[t, j] and k - ult < finestra:
                    if R[t, j] > 75: blocc += 1
                    else: S[t, j] = True
            rp = R[t, j]
    return S, B, blocc

@njit
def esiti(o, h, l, c, B, A, es, kk, rr, maxg, usa_target, esci_ema):
    """Per OGNI giorno-titolo in B: compra all'apertura successiva e segue fino all'uscita.
    Restituisce R lordo, prezzo ingresso/rischio (per i costi) e giorno di uscita."""
    T, K = c.shape; G = np.full((T, K), np.nan); W = np.full((T, K), np.nan); X = np.full((T, K), -1, np.int32)
    for j in range(K):
        for t in range(T - 1):
            if not B[t, j]: continue
            i = t + 1
            while i < T and np.isnan(c[i, j]): i += 1
            if i >= T or i - t > 5: continue
            e = o[i, j]; r = kk * A[t, j]; st = e - r; tg = e + rr * r
            if st <= 0: continue
            px = np.nan; n = 0; ul = e; s = i; fuori = False
            while s < T:
                if not np.isnan(c[s, j]):
                    if fuori: px = o[s, j]; break
                    if s > i and o[s, j] <= st: px = o[s, j]; break
                    if s > i and usa_target and o[s, j] >= tg: px = o[s, j]; break
                    if l[s, j] <= st: px = st; break
                    if usa_target and h[s, j] >= tg: px = tg; break
                    ul = c[s, j]; n += 1
                    if (maxg > 0 and n >= maxg) or (esci_ema and ul < es[s, j]): fuori = True
                s += 1
            if s >= T: px = ul; s = T - 1
            G[t, j] = (px - e) / r; W[t, j] = e / r; X[t, j] = s
    return G, W, X

@njit
def portafoglio(o, h, l, c, S, A, es, ultimo, t0, t1, seed, N, rischio, tetto, costo, kk, rr, maxg, usa_target, esci_ema, prio, modo, tasso, filtro):
    """modo 0 = segnali S; 1 = ingressi a caso in S (che in quel caso e' la base) con probabilita' prio[t,0].
    Restituisce curva, numero operazioni, operazioni vinte, guadagni, perdite, esposizione, scambi, durata, rendimenti singoli."""
    np.random.seed(seed); T, K = c.shape
    cash = 1.0; eq = np.zeros(t1 - t0 + 1); ex = np.zeros(t1 - t0 + 1)
    q = np.zeros(K); st = np.zeros(K); tg = np.zeros(K); ep = np.zeros(K); ng = np.zeros(K, np.int64); fuori = np.zeros(K, np.bool_)
    lc = np.zeros(K); inn = np.zeros(K, np.bool_); rk = np.zeros(K); att = np.zeros(K, np.int64); pq = np.zeros(K)
    tr = []; scambi = 0.0; E = 1.0
    for t in range(t0, t1 + 1):
        cash *= 1 + tasso[t]
        for j in range(K):   # 1) uscite decise ieri, all'apertura
            if inn[j] and fuori[j] and not np.isnan(c[t, j]):
                v = q[j] * o[t, j]; cash += v * (1 - costo); scambi += v / E
                tr.append((o[t, j] * (1 - costo) / (ep[j] * (1 + costo)) - 1, v * (1 - costo) - q[j] * ep[j] * (1 + costo), ng[j], t)); inn[j] = False
        for j in range(K):   # 2) ingressi all'apertura
            if pq[j] > 0:
                if np.isnan(c[t, j]): pq[j] = 0; continue
                p = o[t, j]; r = rk[j]; n = min(pq[j], cash / (p * (1 + costo))); pq[j] = 0
                if n * p < 0.005 * E or p - r <= 0: continue
                cash -= n * p * (1 + costo); scambi += n * p / E
                q[j] = n; ep[j] = p; st[j] = p - r; tg[j] = p + rr * r; ng[j] = 0; fuori[j] = False; inn[j] = True
        e = cash; inv = 0.0
        for j in range(K):   # 3) stop e target nella giornata
            if not inn[j]: continue
            if np.isnan(c[t, j]):
                if t > ultimo[j]:
                    v = q[j] * lc[j]; cash += v * (1 - costo); e += v * (1 - costo); inn[j] = False
                    tr.append((lc[j] * (1 - costo) / (ep[j] * (1 + costo)) - 1, v * (1 - costo) - q[j] * ep[j] * (1 + costo), ng[j], t))
                else: e += q[j] * lc[j]; inv += q[j] * lc[j]
                continue
            px = np.nan
            if ng[j] > 0 and (o[t, j] <= st[j] or (usa_target and o[t, j] >= tg[j])): px = o[t, j]
            elif l[t, j] <= st[j]: px = st[j]
            elif usa_target and h[t, j] >= tg[j]: px = tg[j]
            if not np.isnan(px):
                v = q[j] * px; cash += v * (1 - costo); e += v * (1 - costo); scambi += v / E; inn[j] = False
                tr.append((px * (1 - costo) / (ep[j] * (1 + costo)) - 1, v * (1 - costo) - q[j] * ep[j] * (1 + costo), ng[j], t))
            else:
                lc[j] = c[t, j]; ng[j] += 1; e += q[j] * c[t, j]; inv += q[j] * c[t, j]
                if (maxg > 0 and ng[j] >= maxg) or (esci_ema and c[t, j] < es[t, j]): fuori[j] = True
        E = e; eq[t - t0] = E; ex[t - t0] = inv / E
        lib = N
        for j in range(K):
            if inn[j] and not fuori[j]: lib -= 1
        if lib <= 0 or t == t1 or not filtro[t]: continue
        cand = []
        for j in range(K):
            if S[t, j] and not inn[j]:
                if modo == 1:
                    if np.random.random() < prio[t, 0]: cand.append((np.random.random(), j))
                elif prio.shape[1] > 1: cand.append((-prio[t, j] if not np.isnan(prio[t, j]) else 9.0, j))
                else: cand.append((np.random.random(), j))
        cand.sort()
        for z in range(min(lib, len(cand))):
            j = cand[z][1]; rk[j] = kk * A[t, j]; pq[j] = min(rischio * E / rk[j], tetto * E / c[t, j])
    return eq, ex, tr, scambi

def metriche(eq, rf, bench=None):
    """eq e rf giornalieri (rf = rendimento giornaliero T-bill). Sharpe e Sortino sul rendimento in eccesso al T-bill."""
    r = eq.pct_change().dropna(); x = r - rf.reindex(r.index).fillna(0); yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1; dd = (eq / eq.cummax() - 1).min()
    d = dict(cagr=cagr, totale=eq.iloc[-1] / eq.iloc[0] - 1, vol=r.std() * 252 ** .5, sharpe=x.mean() / x.std() * 252 ** .5,
             sortino=x.mean() / np.sqrt((np.minimum(x, 0) ** 2).mean()) * 252 ** .5, mdd=dd, calmar=cagr / -dd)
    a = eq.resample("YE").last(); a = a / a.shift().fillna(eq.iloc[0]) - 1; d.update(anno_max=a.max(), anno_min=a.min())
    if bench is not None:
        b = bench.pct_change().reindex(r.index) - rf.reindex(r.index).fillna(0); d["beta"] = x.cov(b) / b.var(); d["alpha"] = (x.mean() - d["beta"] * b.mean()) * 252
        e = x - d["alpha"] / 252 - d["beta"] * b; d["t_alpha"] = d["alpha"] / 252 / (e.std() / len(e) ** .5)
    return d

def serie(v):
    m = k = 0
    for x in v: k = k + 1 if x else 0; m = max(m, k)
    return m

def metriche_trade(tr):
    a = np.array([(x[0], x[1], x[2]) for x in tr]); w = a[:, 1] > 0
    return dict(n=len(a), win=w.mean(), media_win=a[w, 0].mean(), media_loss=a[~w, 0].mean(), pf=a[w, 1].sum() / -a[~w, 1].sum(), exp=a[:, 0].mean(),
                durata=a[:, 2].mean(), serie_win=serie(w), serie_loss=serie(~w))
