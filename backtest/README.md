# Backtest Python della strategia SMA + RSI (long only)

Replica in Python delle regole di `strategies/sma_rsi_pullback_long.pine`.

| File | Cosa fa |
| --- | --- |
| `bt.py` | Motore per singolo titolo (segnale a chiusura, ingresso all'apertura successiva, stop/target intrabar, costi) e metriche |
| `analysis.py` | Test su Disney (DIS) contro Buy & Hold DIS, SPY, URTH |
| `universe.py` | Universo S&P 500 storico da [fja05680/sp500](https://github.com/fja05680/sp500) (`sp500_ticker_start_end.csv`) + prezzi Yahoo |
| `sp_pooled.py` | Tutti i trade di tutti i titoli, solo quando il titolo era nell'indice, e confronto con ingressi casuali |
| `sp_portfolio.py` / `sp_run.py` | Simulazione di portafoglio (max N posizioni, rischio % per trade) |
| `sp_extra.py` | 20 seed strategia vs ingressi casuali, Monte Carlo a blocchi, griglia di parametri |

Dati: JSON della chart API di Yahoo (`query1.finance.yahoo.com/v8/finance/chart/<TICKER>`) salvati in una cartella.
Gli script S&P 500 usano i percorsi `/tmp/sp/` (membri e prezzi) e `/tmp/bt/data/` (SPY, URTH): modificali in testa ai file se serve.

## macd/ — strategia MACD Luca long/short

| File | Cosa fa |
| --- | --- |
| `macd/macd_bt.py` | Motore long/short per singolo strumento con la semantica di TradingView (stop/TP ricalcolati con l'ATR corrente, attivi dal giorno dopo l'ingresso) |
| `macd/pooled.py`, `macd/pooled_report.py` | Ogni titolo S&P 500 da solo, confronto con ingressi casuali (20 seed) |
| `macd/portfolio.py`, `macd/port_run.py` | Portafoglio con 5/10/20 posizioni, costi zero/base/stress, confronto con SPY e URTH |
| `macd/isoos.py` | In-sample 2001-2017 / out-of-sample 2018-2026 e rendimenti annui |
| `macd/sensitivity.py` | Sensibilità un parametro alla volta |
| `macd/montecarlo.py` | Monte Carlo a blocchi, 10.000 percorsi di 10 anni |
