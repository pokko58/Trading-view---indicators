"""Backtest Python della strategia Pine 'G87E parametrized' (grafico daily, azioni S&P 500).
Semantica TradingView replicata (process_orders_on_close=true):
- alla chiusura della barra t, se flat: LONG se close>close[3] OR close>close[12] OR close>close[30];
  SHORT se close<close[3] OR close<close[12] OR close<close[30]. Entrambi gli ordini partono nella stessa barra
  quando i segnali sono misti: L viene eseguito e poi S lo ribalta (pyramiding=1) -> posizione finale SHORT,
  con una commissione extra (apertura+chiusura del long fantasma). entry_mode=0 replica questo.
  entry_mode=1: variante pulita (long solo se tutti e 3 su, short solo se tutti e 3 giù, altrimenti niente).
  entry_mode=2: direzione casuale (test nullo), stessa tempistica.
- ingresso al close della barra del segnale; strategy.exit attivo dalla barra successiva, ricalcolato ogni barra
  con l'ATR della barra precedente: stop = entry -/+ stopMult*ATR, trailing attivato a +trailMult*ATR con offset trailMult*ATR.
- trail_model=0: percorso intrabar di TradingView senza bar magnifier (O->H->L->C se il massimo è più vicino all'apertura,
  altrimenti O->L->H->C). trail_model=1: trailing aggiornato solo a fine giornata (eseguibile con dati daily).
- uscita a tempo al close quando bar_index - entrata >= maxBars; dopo uno stop si rientra al close della stessa barra.
- size come lo script con liveMode=false: nozionale = min(risk/(stopMult*ATR/close), 0.90) del capitale di riferimento (non composto)."""
import numpy as np, pandas as pd
from numba import njit

@njit(cache=True)
def _bar(side, O, H, L, C, stop, act, off, active, best, model):
    # lavora nello spazio "long": per gli short i prezzi vengono negati
    if side < 0:
        O, H, L, C = -O, -L, -H, -C
        stop, act = -stop, -act
    level = stop
    if active and best - off > level: level = best - off
    if O <= level:
        px = O
        return True, (px if side > 0 else -px), active, best, 1
    if model == 1:
        if L <= level:
            return True, (level if side > 0 else -level), active, best, 2 if level > stop else 1
        if H >= act:
            if not active: active = True; best = H
            elif H > best: best = H
        return False, 0.0, active, best, 0
    if O >= act:
        if not active: active = True; best = O
        elif O > best: best = O
    if (H - O) < (O - L): p1, p2 = H, L
    else: p1, p2 = L, H
    cur = O
    for k in range(3):
        p = p1 if k == 0 else (p2 if k == 1 else C)
        if p > cur:
            if active:
                if p > best: best = p
            elif p >= act:
                active = True; best = p
        elif p < cur:
            level = stop
            if active and best - off > level: level = best - off
            if p <= level:
                return True, (level if side > 0 else -level), active, best, 2 if level > stop else 1
        cur = p
    return False, 0.0, active, best, 0

@njit(cache=True)
def sim(o, h, l, c, atr, allowed, t0, t1, stopMult, trailMult, maxBars, risk, com, slip, borrow,
        entry_mode, model, rnd, plong, lb1, lb2, lb3):
    n = len(c)
    pnl = np.zeros(n)          # P&L giornaliero in unità di capitale di riferimento
    expo = np.zeros(n)         # esposizione netta (nozionale firmato / capitale)
    T = 0
    tr_e = np.zeros(n, np.int64); tr_x = np.zeros(n, np.int64); tr_s = np.zeros(n, np.int64)
    tr_r = np.zeros(n); tr_p = np.zeros(n); tr_w = np.zeros(n, np.int64); tr_f = np.zeros(n)
    side = 0; q = 0.0; epx = 0.0; ei = 0; active = False; best = 0.0; acc = 0.0; f0 = 0.0
    lbmax = max(lb1, max(lb2, lb3))
    for t in range(t0, t1 + 1):
        exited = False
        if side != 0 and t > ei:
            a = atr[t - 1]
            stop = epx - side * stopMult * a; act = epx + side * trailMult * a; off = trailMult * a
            bs = best
            ex, px, active, bs, why = _bar(side, o[t], h[t], l[t], c[t], stop, act, off, active, bs, model)
            best = bs
            if ex:
                fill = px * (1 - side * slip)
                g = side * q * (fill - epx) - q * fill * com
                acc += g
                tr_x[T] = t; tr_w[T] = why; tr_p[T] = acc; tr_r[T] = acc / f0
                T += 1; side = 0; exited = True
            elif t - ei >= maxBars:
                fill = c[t] * (1 - side * slip)
                g = side * q * (fill - epx) - q * fill * com
                acc += g
                tr_x[T] = t; tr_w[T] = 3; tr_p[T] = acc; tr_r[T] = acc / f0
                T += 1; side = 0; exited = True
            if side != 0 and borrow > 0 and side < 0:
                acc -= q * c[t] * borrow / 252.0
        can_enter = side == 0 and allowed[t] and t >= lbmax and atr[t] == atr[t] and atr[t] > 0 and t < t1
        if exited and tr_w[T - 1] == 3: can_enter = False
        if can_enter:
            up = (c[t] > c[t - lb1]) or (c[t] > c[t - lb2]) or (c[t] > c[t - lb3])
            dn = (c[t] < c[t - lb1]) or (c[t] < c[t - lb2]) or (c[t] < c[t - lb3])
            s = 0; extra = 0.0
            if entry_mode == 0:
                if dn: s = -1
                elif up: s = 1
                if up and dn: extra = 2.0
            elif entry_mode == 1:
                if up and not dn: s = 1
                elif dn and not up: s = -1
            else:
                if up or dn: s = 1 if rnd[t] < plong else -1
            if s != 0:
                f = risk / (stopMult * atr[t] / c[t])
                if f > 0.9: f = 0.9
                side = s; f0 = f; epx = c[t] * (1 + s * slip); q = f / epx; ei = t
                active = False; best = 0.0
                acc = -f * com * (1.0 + extra)
                tr_e[T] = t; tr_s[T] = s; tr_f[T] = f
        if side != 0:
            expo[t] = side * q * c[t]
        val = (side * q * (c[t] - epx) + acc) if side != 0 else 0.0
        pnl[t] = val  # valore del trade aperto (0 se flat)
    return T, tr_e, tr_x, tr_s, tr_r, tr_p, tr_w, tr_f, pnl, expo

def run(df, allowed=None, start="2001-01-01", end=None, stopMult=1.5, trailMult=0.2, maxBars=5, riskPct=1.0,
        com=0.0005, slip=0.0, borrow=0.0, entry_mode=0, model=0, seed=None, plong=0.5, lbs=(3, 12, 30), atrLen=14):
    o, h, l, c = (df[k].to_numpy(np.float64) for k in ["open", "high", "low", "close"])
    pc = np.r_[np.nan, c[:-1]]
    trr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    atr = pd.Series(trr).ewm(alpha=1 / atrLen, adjust=False, min_periods=atrLen).mean().to_numpy()  # ta.atr = RMA
    n = len(c); al = np.ones(n, bool) if allowed is None else np.asarray(allowed, bool)
    idx = df.index; t0 = int(idx.searchsorted(pd.Timestamp(start)))
    t1 = n - 1 if end is None else int(idx.searchsorted(pd.Timestamp(end), "right")) - 1
    if t1 <= t0 + 1: return None, None
    rnd = np.random.default_rng(seed).random(n) if seed is not None else np.zeros(n)
    T, e, x, s, r, p, w, f, val, expo = sim(o, h, l, c, atr, al, t0, t1, stopMult, trailMult, maxBars, riskPct / 100,
                                            com, slip, borrow, entry_mode, model, rnd, plong, *lbs)
    tr = pd.DataFrame(dict(entry_i=e[:T], exit_i=x[:T], side=s[:T], ret=r[:T], pnl=p[:T], why=w[:T], f=f[:T]))
    # serie del P&L cumulato: somma dei trade chiusi + valore del trade aperto
    closed = np.zeros(n); np.add.at(closed, tr.exit_i.to_numpy(), tr.pnl.to_numpy())
    cum = np.cumsum(closed) + val
    # se un trade si chiude e un altro apre nella stessa barra, val contiene il nuovo trade: corretto per costruzione
    daily = np.diff(np.r_[0.0, cum])
    S = pd.Series(daily, index=idx).iloc[t0:t1 + 1]
    tr["entry"] = idx[tr.entry_i]; tr["exit"] = idx[tr.exit_i]; tr["bars"] = tr.exit_i - tr.entry_i
    tr["why"] = tr.why.map({1: "stop", 2: "trailing", 3: "tempo"})
    return S, tr.assign(expo_mean=float(np.abs(expo[t0:t1 + 1]).mean()))
