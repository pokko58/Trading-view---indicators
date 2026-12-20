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
