"""Da 'S&P 500 Ticker Intervals.csv' e sp500_changes.csv a intervalli con il ticker Yahoo finale (segue i cambi di nome: FB -> META).
Uso: python membri.py intervalli.csv changes.csv uscita.csv"""
import sys, pandas as pd
iv = pd.read_csv(sys.argv[1], parse_dates=["start_date", "end_date"], keep_default_na=False, na_values={"end_date": [""]})
ch = pd.read_csv(sys.argv[2], parse_dates=["date"], keep_default_na=False)
rn = ch[(ch.reason == "rename") & (ch.action == "remove")]
def final(t, end):
    while pd.notna(end):  # finche' l'intervallo finisce con un cambio di nome, passa al ticker nuovo
        r = rn[(rn.ticker == t) & ((rn.date - end).abs() <= pd.Timedelta(days=5))]
        if r.empty or not r.iloc[0].related: break
        n = r.iloc[0].related
        k = iv[(iv.ticker == n) & ((iv.start_date - end).abs() <= pd.Timedelta(days=5))]
        if k.empty: break
        t, end = n, k.iloc[0].end_date
    return t
iv["yahoo"] = [final(t, e) for t, e in zip(iv.ticker, iv.end_date)]
iv = iv[iv.end_date.isna() | (iv.end_date >= "2000-01-01")]
iv.rename(columns={"ticker": "orig", "yahoo": "ticker"}).to_csv(sys.argv[3], index=False)
print(len(iv), "intervalli", iv.yahoo.nunique(), "ticker Yahoo", (iv.yahoo != iv.ticker).sum(), "seguiti dopo cambio nome")
