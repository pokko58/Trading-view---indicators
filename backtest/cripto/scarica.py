"""Scarica le candele giornaliere spot Binance di TUTTE le coppie USDT, anche quelle tolte dal listino.

Fonte: archivio pubblico ufficiale data.binance.vision (bucket S3). Uso: python3 scarica.py CARTELLA
Produce CARTELLA/candele.pkl (indice: symbol, data; colonne open high low close qvol).
"""
import io
import pathlib
import re
import sys
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

BASE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
RADICE = "data/spot/monthly/klines/"
OUT = pathlib.Path(sys.argv[1])


SESSIONE = requests.Session()  # connessioni riutilizzate: molto piu' veloce
SESSIONE.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=64, max_retries=5))


def leggi(url):
    r = SESSIONE.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def elenca(prefisso, delimitatore=""):
    segno, trovati = "", []
    while True:
        q = urllib.parse.urlencode({"prefix": prefisso, "delimiter": delimitatore, "marker": segno})
        x = leggi(f"{BASE}?{q}").decode()
        v = re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>" if delimitatore else r"<Key>(.*?)</Key>", x)
        trovati += v
        if "<IsTruncated>true" not in x or not v:
            return trovati
        segno = v[-1]


def scarica_simbolo(s):
    """Salva ogni simbolo appena finito, cosi' un'interruzione non fa perdere il lavoro."""
    f = OUT / "simboli" / f"{s}.pkl"
    if f.exists():
        return
    parti = []
    for k in elenca(f"{RADICE}{s}/1d/"):
        if not k.endswith(".zip"):
            continue
        z = zipfile.ZipFile(io.BytesIO(leggi(f"{BASE}/{urllib.parse.quote(k)}")))
        d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 7])
        parti.append(d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float))
    if not parti:
        return
    d = pd.concat(parti)
    d.columns = ["t", "open", "high", "low", "close", "qvol"]
    ms = d.t.where(d.t < 1e14, d.t / 1000)  # dal 2025 i tempi sono in microsecondi
    d["data"] = pd.to_datetime(ms, unit="ms").dt.normalize()
    d["symbol"] = s
    d = d.drop(columns="t").drop_duplicates("data")
    tmp = f.with_suffix(".tmp")
    d.to_pickle(tmp)
    tmp.rename(f)


if __name__ == "__main__":
    simboli = [p.split("/")[-2] for p in elenca(RADICE, "/")]
    simboli = [s for s in simboli if s.endswith("USDT")]
    print(len(simboli), "coppie USDT")
    (OUT / "simboli").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(64) as ex:
        list(ex.map(scarica_simbolo, simboli))
    t = pd.concat([pd.read_pickle(f) for f in sorted((OUT / "simboli").glob("*.pkl"))])
    t = t.set_index(["symbol", "data"]).sort_index()
    t.to_pickle(OUT / "candele.pkl")
    print(t.shape, t.index.get_level_values(0).nunique(), t.index.get_level_values(1).min(), t.index.get_level_values(1).max())
