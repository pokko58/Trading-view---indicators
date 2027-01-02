# Esito EMA 50/200 + RSI + ATR (02/01/2027): NON PROMOSSA, 3 criteri su 6

Report completo: https://claude.ai/artifact/1dJCCcPFHrnzffESF9jR5L

| | 2000-2018 | SPY | 2019-2026 | SPY |
|---|---|---|---|---|
| CAGR | 4,1% | 4,8% | 5,4% | 15,9% |
| Sharpe | 0,24 | 0,26 | 0,23 | 0,72 |
| Calo massimo | -50% | -55% | -32% | -34% |

- Segnale contro gli altri titoli in trend dello stesso giorno: +0,018 R, t 2,1 (serviva 3). Fuori campione +0,013 R, t 0,9.
- Meglio del 56% dei portafogli a caso (serviva 95%); fuori campione 29%.
- 20 varianti vicine su 21 positive, la migliore rende 5,6% l'anno. Nessuno dei 4 miglioramenti dichiarati cambia il verdetto; SPY > SMA200 riduce il calo massimo da -49% a -28% senza aggiungere rendimento.
- Yahoo copre il 73% delle presenze nell'indice: survivorship bias residuo, a favore della strategia.

## Rifare il test
```
python membri.py "S&P 500 Ticker Intervals.csv" sp500_changes.csv membri.csv   # file da github.com/fja05680/sp500
python scarica.py membri.csv prezzi/
python prova_motore.py
python prova_portafoglio.py membri.csv prezzi/
python studio.py membri.csv prezzi/ risultati.json tutto
python leggi_risultati.py risultati.json
```
Servono numpy, pandas, numba. La versione TradingView (`ema_rsi_pullback_long.pine`) non e' stata ancora compilata su TradingView.
