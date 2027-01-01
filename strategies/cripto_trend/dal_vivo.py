"""Osservazione dal vivo della strategia cripto_trend, senza soldi. Regole in DAL_VIVO.md.

Uso: python3 dal_vivo.py CARTELLA_DATI CARTELLA_REGISTRO [PRIMO_LUNEDI]
Da lanciare di martedi': servono la candela di domenica (decisione) e quella di lunedi' (prezzo di acquisto).
Rilegge i dati da zero, ricalcola tutto dall'inizio e confronta con quanto gia' scritto nel registro,
che non viene mai modificato: si aggiungono solo righe.
"""
import io
import pathlib
import sys
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import cripto_trend as m
import scarica as s

STORIA = "2025-07"  # fissa: lo stato dei canali deve partire sempre dallo stesso punto
CAPITALE = 10_000


def candele(simbolo, mesi):
    """Mesi chiusi dall'archivio mensile; i giorni dei mesi non ancora pubblicati da quello giornaliero."""
    chiavi = [k for k in s.elenca(f"{s.RADICE}{simbolo}/1d/") if k.endswith(".zip") and k[-11:-4] >= STORIA]
    fatti = {k[-11:-4] for k in chiavi}
    for mese in mesi:
        if mese not in fatti:
            pre = s.RADICE.replace("monthly", "daily") + f"{simbolo}/1d/{simbolo}-1d-{mese}-"
            chiavi += [k for k in s.elenca(pre) if k.endswith(".zip")]
    parti = []
    for k in chiavi:
        z = zipfile.ZipFile(io.BytesIO(s.leggi(f"{s.BASE}/{urllib.parse.quote(k)}")))
        d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 7])
        parti.append(d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float))
    if not parti:
        return None
    d = pd.concat(parti)
    d.columns = ["t", "open", "high", "low", "close", "qvol"]
    d["data"] = pd.to_datetime(d.t.where(d.t < 1e14, d.t / 1000), unit="ms").dt.normalize()
    d["symbol"] = simbolo
    return d.drop(columns="t").drop_duplicates("data")


def scarica(cartella):
    oggi = pd.Timestamp.now(tz="UTC").tz_localize(None)
    mesi = [str(p) for p in pd.period_range(oggi - pd.DateOffset(months=2), oggi, freq="M")]
    simboli = [p.split("/")[-2] for p in s.elenca(s.RADICE, "/")]
    simboli = [x for x in simboli if x.endswith("USDT")]
    with ThreadPoolExecutor(64) as ex:
        t = pd.concat([d for d in ex.map(lambda x: candele(x, mesi), simboli) if d is not None])
    cartella.mkdir(parents=True, exist_ok=True)
    t.set_index(["symbol", "data"]).sort_index().to_pickle(cartella / "candele.pkl")


def main():
    dati, registro = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    inizio = pd.Timestamp(sys.argv[3] if len(sys.argv) > 3 else "2027-01-04")
    if not (dati / "candele.pkl").exists():
        scarica(dati)
    d = m.Dati(*m.carica(dati))
    ultimo = d.c["BTC"].last_valid_index()
    lunedi = ultimo - pd.Timedelta(days=ultimo.dayofweek)
    if lunedi < inizio:
        sys.exit(f"Dati fino al {ultimo:%d/%m/%Y}: il primo lunedi' ({inizio:%d/%m/%Y}) non e' ancora disponibile.")
    i = d.giorni.get_loc(lunedi)
    spariti = d.nomi[(d.c.iloc[i - 2].notna() & d.c.iloc[i].isna()).values]
    if len(spariti) > 10:
        sys.exit(f"STOP: {len(spariti)} monete senza candela di lunedi'. Archivio incompleto, riprovare domani.")

    W = pd.DataFrame(d.pesi(m.BASE), d.giorni, d.nomi)
    righe = []
    for g in pd.date_range(inizio, lunedi, freq="7D"):
        w = W.loc[g - pd.Timedelta(days=1)]
        w = w[w > 0]
        righe += [dict(lunedi=f"{g:%Y-%m-%d}", moneta=k, peso=round(x, 5), apertura=d.o.at[g, k]) for k, x in w.items()]
        righe.append(dict(lunedi=f"{g:%Y-%m-%d}", moneta="LIQUIDITA", peso=round(1 - w.sum(), 5), apertura=1.))
    calcolo = pd.DataFrame(righe)
    f = registro / "registro.csv"
    registro.mkdir(parents=True, exist_ok=True)
    if f.exists():
        scritto = pd.read_csv(f)
        u = scritto.merge(calcolo, on=["lunedi", "moneta"], how="left", suffixes=("", "_ora"))
        diversi = u[~np.isclose(u.peso, u.peso_ora.fillna(-1), atol=2e-4)]
        if len(diversi):
            print("ATTENZIONE, pesi passati diversi da quelli registrati (fa fede il registro):\n", diversi.to_string())
        nuove = calcolo[~calcolo.lunedi.isin(scritto.lunedi)]
        nuove.to_csv(f, mode="a", header=False, index=False)
    else:
        nuove = calcolo
        nuove.to_csv(f, index=False)
    scritto = pd.read_csv(f)

    # il valore segue i pesi REGISTRATI, non quelli ricalcolati
    R = W * 0
    for g, x in scritto[scritto.moneta != "LIQUIDITA"].groupby("lunedi"):
        R.loc[pd.Timestamp(g) - pd.Timedelta(days=1), x.moneta] = x.peso.values
    v, _, altro = m.simula(d, R.values, m.BASE, inizio, lunedi)
    p, _, _ = m.simula(d, d.pesi(m.BASE, passivo=True), m.BASE, inizio, lunedi)
    prima = inizio - pd.Timedelta(days=1)
    spy = m.yahoo("SPY", dati).reindex(d.giorni).ffill()
    valori = pd.DataFrame({"strategia": v, "paniere": p, "bitcoin": d.c["BTC"][inizio:lunedi] / d.c.at[prima, "BTC"],
                           "spy": spy[inizio:lunedi] / spy[prima]})
    (valori * CAPITALE).round(2).to_csv(registro / "valori.csv", index_label="giorno")
    calo = (valori.strategia / np.maximum(valori.strategia.cummax(), 1) - 1).min()
    print(f"Lunedi' {lunedi:%d/%m/%Y}, settimana {(lunedi - inizio).days // 7 + 1}, righe nuove {len(nuove)}")
    print((valori.iloc[-1] * CAPITALE).round(0).to_dict(), f"calo massimo {calo:.1%}, investito in media {altro['esposizione']:.0%}")
    print(scritto[scritto.lunedi == f"{lunedi:%Y-%m-%d}"].to_string(index=False))
    if len(spariti):
        print("Monete senza candela di lunedi':", list(spariti))


if __name__ == "__main__":
    main()
