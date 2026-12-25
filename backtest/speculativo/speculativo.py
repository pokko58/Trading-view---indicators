"""Quanto spesso 10.000 diventano 100.000? Leva sul Nasdaq 100 / S&P 500, Bitcoin, trade 1:3.

Regole fissate prima di vedere i risultati, nessuna ottimizzazione.
Leva simulata con ribilanciamento giornaliero: tasso T-bill 3 mesi + 0,5% sul prestito, piu' costo annuo.
Trend: chiusura > SMA200, eseguito alla chiusura successiva; altrimenti liquidita' al T-bill.
Limiti: indici senza dividendi, tutto in USD, prima delle tasse, controllo solo a fine giornata,
finestre sovrapposte (quindi pochi episodi davvero indipendenti).
Uso: python3 speculativo.py CARTELLA_DATI   (scarica da Yahoo i file mancanti)
"""
import json
import pathlib
import subprocess
import sys

import numpy as np
import pandas as pd

DATI = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/speculativo")
FINE = "2026-12-24"  # escluso: candela ancora aperta
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=300000000&period2=1798000000&interval=1d"


def carica(simbolo):
    f = DATI / f"{simbolo}.json"
    if not f.exists():
        DATI.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sf", "-A", "Mozilla/5.0", URL.format(simbolo), "-o", str(f)], check=True)
    r = json.loads(f.read_text())["chart"]["result"][0]
    s = pd.Series(r["indicators"]["quote"][0]["close"],
                  index=pd.to_datetime(r["timestamp"], unit="s").normalize(), dtype=float).dropna()
    s = s[~s.index.duplicated()]
    return s[s.index < FINE]


def leva(prezzi, tbill, L, costo_annuo, giorni=252):
    r = prezzi.pct_change().dropna()
    rf = tbill.reindex(r.index).ffill().bfill()
    spread = 0.005 if L > 1 else 0
    return r * L - (L - 1) * (rf + spread) / giorni - costo_annuo / giorni, rf / giorni


def trend(prezzi, r, rf, costo):
    media = prezzi.rolling(200).mean()
    segnale = (prezzi > media).astype(float).where(media.notna())
    pos = segnale.shift(2).reindex(r.index).dropna()
    return pos * r[pos.index] + (1 - pos) * rf[pos.index] - pos.diff().abs().fillna(0) * costo


def finestre(r, anni, giorni):
    """Una partenza al mese; tocchi misurati sulle chiusure."""
    e = np.concatenate([[1], np.cumprod(1 + r.values)])
    H = anni * giorni
    A = np.array([e[i:i + H + 1] / e[i] for i in range(0, len(e) - H, giorni // 12)])
    if not len(A):
        return None
    return dict(n=len(A), p10x=(A >= 10).any(1).mean(), p2x=(A >= 2).any(1).mean(),
                meta=(A.min(1) <= .5).mean(), meno80=(A.min(1) <= .2).mean(),
                in_perdita=(A[:, -1] < 1).mean(), mediana=np.median(A[:, -1]), massimo=A.max())


def esiti(r, anni, giorni):
    """Valore finale di 10.000 e calo massimo dal picco dentro ogni finestra."""
    e = np.concatenate([[1], np.cumprod(1 + r.values)])
    H = anni * giorni
    A = np.array([e[i:i + H + 1] / e[i] for i in range(0, len(e) - H, giorni // 12)])
    fine = A[:, -1] * 10000
    calo = (A / np.maximum.accumulate(A, axis=1) - 1).min(1)
    p10, p50, p90 = np.quantile(fine, [.1, .5, .9])
    return dict(n=len(A), p10=p10, mediana=p50, p90=p90, sotto_10000=(fine < 10000).mean(),
                almeno_20000=(fine >= 20000).mean(), almeno_30000=(fine >= 30000).mean(),
                calo_tipico=np.median(calo), calo_peggiore=calo.min())


def trade(vincita, rischio, n=96, percorsi=20000, costo_R=0.1, seme=1):
    """n trade a rischio/rendimento 1:3; probabilita' di 10x e di arrivare prima a -80%."""
    R = np.where(np.random.default_rng(seme).random((percorsi, n)) < vincita, 3., -1.) - costo_R
    P = np.cumprod(1 + rischio * R, axis=1)
    su, giu = P >= 10, P <= .2
    t_su = np.where(su.any(1), su.argmax(1), n)
    t_giu = np.where(giu.any(1), giu.argmax(1), n)
    return dict(p10x=su.any(1).mean(), meno80_prima=(t_giu < t_su).mean(), mediana=np.median(P[:, -1]))


def main():
    tb = carica("%5EIRX") / 100
    ndx, spx, btc = carica("%5ENDX"), carica("%5EGSPC"), carica("BTC-USD")
    serie = {}
    for nome, p in (("NDX", ndx), ("SPX", spx)):
        serie[f"{nome} 1x"] = (leva(p, tb, 1, .002)[0], 252)
        for L, c in ((2, .006), (3, .0095)):
            r, rf = leva(p, tb, L, c)
            serie[f"{nome} {L}x"] = (r, 252)
            serie[f"{nome} {L}x trend"] = (trend(p, r, rf, .0015), 252)
    r, rf = leva(btc, tb, 1, 0, 365)
    serie["BTC"] = (r, 365)
    serie["BTC trend"] = (trend(btc, r, rf, .003), 365)
    righe = []
    for nome, (r, g) in serie.items():
        periodi = (("2014", "2026"), ("2018", "2026")) if g == 365 else (("1979", "2026"), ("1985", "2005"), ("2006", "2026"))
        for da, a in periodi:
            for anni in (2, 5, 10):
                x = finestre(r[da:a], anni, g)
                if x:
                    righe.append(dict(serie=nome, da=da, a=a, anni=anni, **x))
    t = pd.DataFrame(righe).round(3)
    t.to_csv(pathlib.Path(__file__).with_name("risultati_finestre.csv"), index=False)
    print(t.to_string(index=False))
    e5 = pd.DataFrame([dict(serie=k, da=da, **esiti(r[da:], 5, g)) for k, (r, g) in serie.items()
                       for da in (("2014", "2018") if g == 365 else ("1979", "2006"))]).round(3)
    e5.to_csv(pathlib.Path(__file__).with_name("esiti_5_anni.csv"), index=False)
    print(e5.to_string(index=False))
    m = pd.DataFrame([dict(vincita=v, rischio=f, **trade(v, f)) for v in (.25, .30, .35) for f in (.01, .02, .05, .1, .2, .3)]).round(3)
    m.to_csv(pathlib.Path(__file__).with_name("risultati_trade.csv"), index=False)
    print(m.to_string(index=False))


if __name__ == "__main__":
    main()
