"""Verifica del trailing stop: stessi ingressi del backtest daily (modello TradingView), uscita ricalcolata
camminando barre da 60 minuti (ultimi 730 giorni) e da 5 minuti (ultimi 60 giorni) di Yahoo. Prezzi non aggiustati, costi zero."""
import sys, os, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import numpy as np, pandas as pd
from g87_bt import run, _bar
D = "/tmp/g87/intra"
def ld(t, iv):
    r = json.load(open(f"{D}/{t}_{iv}.json"))["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]},
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").tz_localize(None))
    return df.dropna()
P = dict(stopMult=1.5, trailMult=0.2, maxBars=5)
def walk(side, epx, ei, day_idx, c, atr, bars_by_day, model_daily=None):
    active, best = False, 0.0
    for d in range(ei + 1, len(c)):
        a = atr[d - 1]; stop = epx - side * P["stopMult"] * a; act = epx + side * P["trailMult"] * a; off = P["trailMult"] * a
        B = bars_by_day.get(day_idx[d])
        if B is None: return None
        for O, H, L, C in B:
            ex, px, active, best, why = _bar(side, O, H, L, C, stop, act, off, active, best, 0)
            if ex: return side * (px - epx) / epx
        if d - ei >= P["maxBars"]: return side * (c[d] - epx) / epx
    return None
rows = []
for t in sorted({os.path.basename(f).split("_")[0] for f in glob.glob(f"{D}/*_1d.json")}):
    try: dd = ld(t, "1d")
    except Exception: continue
    dd.index = dd.index.normalize(); dd = dd[~dd.index.duplicated(keep="last")]
    c = dd.close.to_numpy(); pc = np.r_[np.nan, c[:-1]]
    trr = np.nanmax(np.vstack([dd.high - dd.low, np.abs(dd.high - pc), np.abs(dd.low - pc)]), axis=0)
    atr = pd.Series(trr).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().to_numpy()
    for iv in ["60m", "5m"]:
        try: ib = ld(t, iv)
        except Exception: continue
        byday = {k: g[["open", "high", "low", "close"]].to_numpy() for k, g in ib.groupby(ib.index.normalize())}
        start = min(byday) + pd.Timedelta(days=1)
        for model in [0, 1]:
            S, tr = run(dd, start=str(start.date()), com=0.0, model=model)
            if tr is None or not len(tr): continue
            for _, x in tr.iterrows():
                epx = c[x.entry_i]
                r_i = walk(x.side, epx, x.entry_i, dd.index, c, atr, byday) if model == 0 else None
                rows.append(dict(tk=t, iv=iv, model=model, side=x.side, r_daily=x.ret + 0.0, r_intra=r_i, why=x.why))
df = pd.DataFrame(rows)
out = {}
for iv in ["60m", "5m"]:
    a = df[(df.iv == iv) & (df.model == 0)].dropna(subset=["r_intra"]); b = df[(df.iv == iv) & (df.model == 1)]
    out[iv] = dict(trades=len(a), tickers=int(a.tk.nunique()),
                   tv_daily_pct=round(a.r_daily.mean() * 100, 3), tv_intraday_pct=round(a.r_intra.mean() * 100, 3),
                   eod_trailing_pct=round(b.r_daily.mean() * 100, 3),
                   tv_daily_long=round(a[a.side > 0].r_daily.mean() * 100, 3), tv_intra_long=round(a[a.side > 0].r_intra.mean() * 100, 3),
                   tv_daily_short=round(a[a.side < 0].r_daily.mean() * 100, 3), tv_intra_short=round(a[a.side < 0].r_intra.mean() * 100, 3),
                   win_daily=round((a.r_daily > 0).mean(), 3), win_intra=round((a.r_intra > 0).mean(), 3))
print(json.dumps(out, indent=1)); json.dump(out, open(os.path.join(HERE, "intraday_check.json"), "w"), indent=1)
