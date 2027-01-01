# Strategie Pine Script

## sma_rsi_pullback_long.pine

Strategia **solo long** che compra i pullback dentro un trend rialzista (SMA 50/200 + RSI 14), con stop su ATR, target a multiplo R e dimensione della posizione basata sul rischio (default 1% del capitale per trade). Commissioni (0,05% per lato) e slippage (2 tick) sono già inclusi.

### Come usarla su TradingView
1. Apri un grafico giornaliero (es. SPY, AAPL, MSFT).
2. Pine Editor → incolla il file → *Aggiungi al grafico*.
3. Apri *Strategy Tester* → *Panoramica / Elenco operazioni / Proprietà*.
4. Aggiungi l'indicatore RSI nativo se vuoi vedere l'oscillatore.

### Cosa verificare prima di fidarsi
- Confronta con il *Buy & Hold* mostrato nello Strategy Tester: se la strategia non lo batte per rendimento/rischio, non serve.
- Prova gli stessi parametri su più titoli e periodi; non ottimizzare su un solo grafico.
- Il segnale usa la chiusura della barra, l'ordine viene eseguito all'apertura successiva: niente look-ahead.

## macd_luca_long_short_daily.pine

Strategia di Luca **long e short**: incrocio MACD/linea del segnale (12, 26, 9) con RSI(14) sotto 50 per il long e sopra 50 per lo short, filtro di trend SMA 200 daily, stop a 2 ATR e target a 4 ATR (o punti fissi), 100% del capitale per trade. Indicatori ancorati al daily con `request.security`.

Backtest Python in `backtest/macd/` (SPY, 7 ETF, S&P 500 storico 2000-2026): **REJECT**. Il lato long non batte ingressi casuali sopra la SMA200, il lato short perde in ogni test, nessuna versione batte il Buy & Hold di SPY.
Attenzione: su grafici intraday i valori daily cambiano durante la giornata, quindi lo storico non coincide con quello che si vede dal vivo.

## fair_value_quantconnect.py

Strategia di Luca per **QuantConnect (LEAN, Python)**, non per TradingView: si incolla in un progetto QuantConnect. Filtri fondamentali (ROIC > 15%, margine FCF > 10%, FCF yield > 5%, debito netto/EBITDA < 2, crescita ricavi 5 anni > 8%, P/E < 20), ingresso con prezzo sotto il 75% del fair value (EPS × 20), RSI(14) < 45 e incrocio rialzista MACD. Uscita al fair value o con stop pari a 1/3 del potenziale. Versione attuale limitata a MSFT.

Codice salvato come fornito, **non ancora sottoposto a backtest qui**. Punti aperti (rilettura del 2026-12-22):
- "Prezzo < 75% di EPS × 20" equivale a P/E < 15. Il P/E di MSFT dal 13/09/2016 non è mai sceso sotto 21 (dati Fiscal.ai, che possono differire un po' da Morningstar), quindi il test non dovrebbe aprire operazioni.
- Con dati daily le versioni recenti di LEAN trasformano gli ordini a mercato intraday in ordini in chiusura: l'acquisto delle 11:00 non è ancora eseguito alle 15:00, `_check_exits` cancella il piano e la posizione resta senza stop né target.
- `set_holdings(..., 1.0)` usa tutto il capitale sul primo titolo: da cambiare prima di riaprire l'universo a più titoli.
- Il fair value in `_monthly_review` può solo salire. Manca l'uscita a 12 mesi.

## gara_di_idee/

Studio per QuantConnect: sei idee azionarie confrontate nello stesso test 2001-2019 con regole fissate prima. Non invia ordini. Regole e soglie in `gara_di_idee/REGOLE.md`.
