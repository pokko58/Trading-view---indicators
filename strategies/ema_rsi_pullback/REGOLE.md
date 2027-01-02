# Trend following EMA 50/200 + RSI 14 + ATR 14: regole fissate prima dei risultati (02/01/2027)

## Regole (segnale a chiusura del giorno t, tutte vere)
1. `close > EMA200` e `EMA50 > EMA200`
2. Correzione verso la EMA 50: in almeno uno degli ultimi 10 giorni (t compreso) `minimo <= EMA50 + 0,5 x ATR14`
3. Ripartenza: RSI(14) passa da <= 50 a > 50 nel giorno t, e candela positiva (`close > open`)
4. Esclusione: RSI > 75

Le righe 2 e 3 traducono in numeri "verso la EMA 50" e "torna sopra 50": 10 giorni e 0,5 ATR sono scelte mie, provate anche diverse.

- Acquisto all'apertura di t+1. Stop = prezzo pagato - 2 ATR(t). Target = prezzo pagato + 4 ATR(t). Nessun'altra uscita.
- Se nello stesso giorno si toccano stop e target vale lo stop. Se l'apertura salta lo stop si esce all'apertura.
- Azioni = 1% del capitale / (2 ATR), massimo 20% del capitale per titolo, massimo 10 posizioni, niente leva. Con troppi segnali si sceglie a caso (media di 50 estrazioni).
- Liquidità non investita a tasso zero. Costi per lato: ottimistico 0,03%, base 0,10%, stress 0,25% (commissioni + spread + slippage).

## Dati
Membri storici dell'S&P 500 giorno per giorno (fja05680/sp500), prezzi Yahoo corretti per split e dividendi, 2000-2026.
Molti titoli usciti dall'indice non hanno prezzi su Yahoo: il survivorship bias è ridotto, NON eliminato, e gonfia i rendimenti assoluti. Perciò il giudizio principale è il confronto con ingressi a caso negli stessi titoli, che hanno lo stesso difetto.

## Criteri (servono tutti, sul 2000-2018)
1. Ogni segnale contro TUTTI i titoli in trend rialzista (regola 1) nello stesso giorno, con le stesse uscite: vantaggio medio in R con **t > 3** (raggruppato per mese)
2. Vantaggio positivo sia nel 2000-2009 sia nel 2010-2018
3. Almeno l'80% delle varianti vicine con vantaggio positivo
4. Portafoglio: CAGR >= 10%, CAGR e Sharpe sopra SPY con dividendi, a costi base
5. Portafoglio migliore del 95% di 200 portafogli con ingressi a caso in trend rialzista
6. Guadagno medio per operazione positivo anche a costi stress

Fuori campione: 2019-2026, calcolato una volta sulla versione centrale e non usato per cambiare regole. Non è del tutto nuovo: una strategia simile (SMA 50/200 + RSI 40) è già stata provata e scartata su 2010-2026.

## Miglioramenti dichiarati prima (solo questi quattro, giudicati sul 2000-2018)
- M1 comprare solo se SPY > SMA200
- M2 nessun target: si esce con lo stop o con chiusura sotto EMA200
- M3 con troppi segnali, precedenza ai titoli saliti di più negli ultimi 6 mesi
- M4 uscita dopo 60 giorni di borsa

## Fasi di mercato
Semestri solari secondo SPY: oltre +5% rialzista, sotto -5% ribassista, il resto laterale.

## Perché dovrebbe funzionare, e perché no
Per: le notizie entrano nei prezzi lentamente (momentum). Contro: a 1-5 settimane le azioni tendono a ritracciare, medie mobili e RSI sono noti a tutti, e comprare DOPO la ripartenza rinuncia a parte del rimbalzo.
"RSI > 75" e "rischio/rendimento < 1:2" non dovrebbero scattare mai: l'RSI è appena sopra 50 e il target è sempre il doppio dello stop.
