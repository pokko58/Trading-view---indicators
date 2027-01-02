"""Scarica OHLC giornalieri Yahoo per tutti i membri storici dell'S&P 500. Uso: python scarica.py membri.csv cartella"""
import sys, os, time, json, urllib.request, urllib.error
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
mem, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
m = pd.read_csv(mem, parse_dates=["start_date", "end_date"], keep_default_na=False, na_values={"end_date": [""]})
m = m[m.end_date.isna() | (m.end_date >= "2000-01-01")]
T = sorted(m.ticker.unique()) + ["SPY", "URTH", "^IRX"]
def get(t):
    f = os.path.join(out, t + ".json")
    if os.path.exists(f): return "ok"
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{t.replace('.', '-').replace('^', '%5E')}?period1=880000000&period2=1798848000&interval=1d&events=div,splits"
    for k in range(5):
        try:
            d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()
            if json.loads(d)["chart"]["result"][0].get("timestamp"): open(f, "wb").write(d); return "ok"
            return "vuoto"
        except urllib.error.HTTPError as e:
            if e.code in (404, 400): return "assente"
            time.sleep(3 * 2 ** k)
        except Exception: time.sleep(3 * 2 ** k)
    return "ERRORE"
with ThreadPoolExecutor(6) as ex: r = dict(zip(T, ex.map(get, T)))
print(pd.Series(r).value_counts().to_dict()); print("errori:", [k for k, v in r.items() if v == "ERRORE"])
