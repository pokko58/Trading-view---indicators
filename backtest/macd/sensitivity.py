"""Sensibilità un parametro alla volta (gli altri al default dello script) sul test pooled S&P 500, costi base.
Per ogni variante: media per trade del segnale meno quella di ingressi casuali con stessa frequenza, filtro di trend e uscite (2 seed),
separando 2000-2017 (in-sample) e 2018-2026 (out-of-sample)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pooled as PL
from pooled import pooled, Pool
from macd_bt import *
VARIANTS = [("default", {})] + [(f"k_sl={v}", dict(k_sl=v)) for v in [1.0, 1.5, 3.0]] + [(f"k_tp={v}", dict(k_tp=v)) for v in [2.0, 3.0, 6.0]] \
    + [(f"rsi={v}/{100-v}", dict(rsi_long=v, rsi_short=100 - v)) for v in [40, 45, 55, 60]] + [("senza RSI", dict(use_rsi=False))] \
    + [(f"sma={v}", dict(sma=v)) for v in [50, 100, 150, 250]] + [("senza SMA", dict(use_sma=False))] \
    + [("MACD 8/17/9", dict(fast=8, slow=17, sig=9)), ("MACD 19/39/9", dict(fast=19, slow=39, sig=9))]
if __name__ == "__main__":
    PL.init(); names = sorted(PL.U)
    done = pd.read_csv('sensitivity_pooled.csv') if os.path.exists('sensitivity_pooled.csv') else pd.DataFrame(columns=['variant'])
    rows = done.to_dict('records')
    with Pool(os.cpu_count(), initializer=PL.init) as pool:
        for nm, v in VARIANTS:
            if nm in set(done.variant): continue
            kw = dict(**v, **COSTS["base"]); cnt = np.zeros(4)
            for tk in names:
                df, al = PL.U[tk]; L, S, eL, eS, a = signals(df, {**P0, **kw}, al); w = df.index >= "2000-01-01"
                cnt += [L[w].sum(), (eL & al)[w].sum(), S[w].sum(), (eS & al)[w].sum()]
            s = pooled(pool, names, kw); print(nm, cnt, len(s), flush=True); r = pd.concat([pooled(pool, names, dict(kw, rand=(cnt[0] / cnt[1], cnt[2] / cnt[3]), seed=sd)) for sd in range(2)])
            for side in [1, -1]:
                for per, a, b in [("IS", "2000", "2017-12-31"), ("OOS", "2018", "2027")]:
                    x = s[(s.side == side) & (s.entry >= a) & (s.entry <= b)]; y = r[(r.side == side) & (r.entry >= a) & (r.entry <= b)]
                    rows.append(dict(variant=nm, side="long" if side > 0 else "short", per=per, n=len(x), mean=x.ret.mean(), rand=y.ret.mean(),
                                     excess=x.ret.mean() - y.ret.mean(), t=(x.ret.mean() - y.ret.mean()) / np.sqrt(x.ret.var() / len(x) + y.ret.var() / len(y)) if len(x) > 1 and len(y) > 1 else np.nan))
            pd.DataFrame(rows).to_csv("sensitivity_pooled.csv", index=False); print(nm, flush=True)
