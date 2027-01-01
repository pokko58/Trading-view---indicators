"""Candele a 15 minuti da Binance (archivio pubblico). Uso: python3 scarica_15m.py CARTELLA"""
import io, re, sys, zipfile, pathlib
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, requests
B = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
O = pathlib.Path(sys.argv[1])
S = requests.Session()
S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=32, max_retries=5))

def mese(k):
    r = S.get(f"{B}/{k}", timeout=60); r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 7])
    return d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float)

for s in ["BTCUSDT", "ETHUSDT", "EURUSDT", "PAXGUSDT"]:
    x = S.get(f"{B}?prefix=data/spot/monthly/klines/{s}/15m/", timeout=60).text
    ks = sorted(re.findall(r"<Key>([^<]*\.zip)</Key>", x))
    with ThreadPoolExecutor(32) as ex:
        d = pd.concat(ex.map(mese, ks))
    d.columns = ["t", "open", "high", "low", "close", "qvol"]
    d.index = pd.to_datetime(d.t.where(d.t < 1e14, d.t / 1000), unit="ms")
    d = d.drop(columns="t").sort_index()
    d = d[~d.index.duplicated()]
    d.to_pickle(O / f"{s}.pkl")
    i = d[:"2024-03"]
    passi = i.index.to_series().diff().dt.total_seconds() / 900
    print(s, len(ks), "mesi", d.index[0], d.index[-1], "buchi IS", int((passi > 1).sum()), "barre senza scambi IS %.1f%%" % (100 * (i.qvol == 0).mean()), "barre piatte IS %.1f%%" % (100 * (i.high == i.low).mean()))
