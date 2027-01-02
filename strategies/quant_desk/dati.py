"""Prezzi Yahoo + membri storici -> pannello comune. Salva dati.npz e un parquet per titolo (caricatore 'local' di Vibe-Trading)."""
import os, json, numpy as np, pandas as pd
from motore import ALTRA_SOCIETA
def load(path):
    r = json.load(open(path))["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    d = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]}, dtype=float); d["adj"] = r["indicators"]["adjclose"][0]["adjclose"]
    d.index = pd.to_datetime(np.array(r["timestamp"]) + r["meta"]["gmtoffset"], unit="s").normalize(); d = d.dropna(); d = d[(d[["open","high","low","close","adj"]] > 0).all(axis=1)]; d = d[~d.index.duplicated(keep="last")]
    f = d.adj / d.close; d["dollari"] = d.close * d.volume; d[["open","high","low","close"]] = d[["open","high","low","close"]].mul(f, axis=0)
    p = d[["open","high","low","close"]]; d["high"] = p.max(axis=1); d["low"] = p.min(axis=1)
    return d.drop(columns="adj")
if __name__ == "__main__":
    spy = load("px/SPY.json"); cal = spy.index[spy.index < "2027-01-01"]; T = len(cal)
    m = pd.read_csv("membri.csv", parse_dates=["start_date","end_date"], keep_default_na=False, na_values={"end_date": [""]})
    nomi, P, M = [], [], []
    for t, g in m.groupby("ticker"):
        f = f"px/{t}.json"
        if t in ALTRA_SOCIETA or not os.path.exists(f): continue
        d = load(f)
        if len(d) < 250: continue
        al = np.zeros(T, bool); primo = cal.searchsorted(d.index[0])
        for a, b in zip(g.start_date, g.end_date):
            a = cal.searchsorted(a); b = T if pd.isna(b) else cal.searchsorted(b)
            if primo <= a + 22: al[a:b] = True
        if not al.any(): continue
        x = d.reindex(cal); al &= x.close.notna().to_numpy(); nomi.append(t); P.append(x.to_numpy()); M.append(al)
    P = np.stack(P, 1); M = np.stack(M, 1); np.savez("dati.npz", P=P, M=M, nomi=nomi, cal=cal.values, spy=spy.reindex(cal).to_numpy()); print(P.shape, M[cal >= "2000"].sum(1).mean())
    c = P[:, :, 3]; r = c[1:] / c[:-1] - 1; print("salti >100% o <-60% da membri:", int(((r > 1) | (r < -.6))[M[1:]].sum()))
    fin = [(n, str(cal[np.flatnonzero(~np.isnan(c[:, j]))[-1]])[:10]) for j, n in enumerate(nomi)]; print("finiti prima del 2026-12-20:", [x for x in fin if x[1] < "2026-12-20"][:40])
