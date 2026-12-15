"""Universo S&P 500 storico (fja05680/sp500) + prezzi Yahoo. Restituisce dict ticker -> (df, allowed)."""
import os, json, numpy as np, pandas as pd
from bt import load

def load_universe(members_csv, px_dir, min_bars=260):
    m = pd.read_csv(members_csv, parse_dates=["start_date", "end_date"])
    out, report = {}, dict(listed=m.ticker.nunique(), no_data=[], reused_or_mismatch=[], short=[], ok=0)
    for t, g in m.groupby("ticker"):
        f = os.path.join(px_dir, f"{t}.json")
        try:
            df = load(f)
        except Exception:
            report["no_data"].append(t); continue
        allowed = np.zeros(len(df), bool)
        for _, r in g.iterrows():
            e = r.end_date if pd.notna(r.end_date) else pd.Timestamp("2100-01-01")
            allowed |= (df.index >= r.start_date) & (df.index < e)
        # ticker riutilizzato: i dati Yahoo iniziano dopo la fine dell'appartenenza
        last_end = g.end_date.max() if g.end_date.notna().all() else None
        if last_end is not None and df.index[0] > last_end:
            report["reused_or_mismatch"].append(t); continue
        if (df[["open","high","low","close"]] <= 0).any().any():
            report["short"].append(t); continue
        if allowed.sum() < 20 or len(df) < min_bars:
            report["short"].append(t); continue
        out[t] = (df, allowed); report["ok"] += 1
    return out, report
