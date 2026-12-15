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
