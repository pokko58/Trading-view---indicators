"""Rilegge il JSON dell'In-Sample: rendimenti, cali, operazioni e peso delle anomalie."""
import json
import pathlib

import numpy as np
import pandas as pd

j = json.loads(pathlib.Path(__file__).with_name("IN_SAMPLE_2005-2019.json").read_text())


def serie(grafico, nome):
    v = j["charts"][grafico]["series"][nome]["values"]
    x = pd.Series([a[-1] for a in v], index=pd.to_datetime([a[0] for a in v], unit="s"))
    return x[~x.index.duplicated(keep="last")].resample("D").last().dropna()


d = pd.DataFrame({"strategia": serie("Strategy Equity", "Equity"),
                  "SPY": serie("Benchmark", "Benchmark")}).ffill().dropna()
anni = (d.index[-1] - d.index[0]).days / 365.25
print("periodo", d.index[0].date(), d.index[-1].date())
print("CAGR %", (((d.iloc[-1] / d.iloc[0]) ** (1 / anni) - 1) * 100).round(1).to_dict())
print("valore finale di 10.000", (d.iloc[-1] / d.iloc[0] * 10000).round(0).to_dict())
print("calo massimo %", ((d / d.cummax() - 1).min() * 100).round(1).to_dict())
a = d.resample("YE").last()
a = pd.concat([d.iloc[[0]], a]).pct_change().dropna() * 100
a.index = a.index.year
print(a.round(1).T.to_string())
r = np.array([t["exitPrice"] / t["entryPrice"] - 1 for t in j["totalPerformance"]["closedTrades"]])
print("operazioni", len(r), "media %", round(r.mean() * 100, 2), "mediana %", round(np.median(r) * 100, 2),
      "migliore %", round(r.max() * 100, 1), "peggiore %", round(r.min() * 100, 1))
# Anomalie: 89 rialzi oltre +300% azzerati. Se fossero prezzi sbagliati che poi rientrano,
# il ritorno (-75%) resta nei panieri. Caso estremo: tutti e 89 nel paniere D BASE (177 titoli).
print("effetto massimo dei ritorni su D BASE: %.1f%% annuo" % (89 * 0.75 / 177 / 15 * 100))
