# Trend su BTC ed ETH per Vembit: regole fissate prima dei risultati (01/01/2027)

Solo test, nessun ordine reale. Codice: `trend.py`, dati: `../bollinger_squeeze/scarica_15m.py`.

**Perché dovrebbe funzionare:** le cripto non hanno utili a cui ancorare il prezzo, chi compra segue chi ha guadagnato e chi è a leva viene liquidato: i movimenti lunghi tendono a durare. Periodi classici delle "tartarughe" (20 giorni per entrare, 10 per uscire), non ottimizzati. Poche operazioni, quindi i costi pesano poco. **Dubbio:** è parente stretto della strategia in `cripto_trend/`, non promossa, e il 2018-2024 è già stato guardato.

## Regole
- BTC/USD ed ETH/USD, candele a 4 ore chiuse, solo long, una posizione per moneta.
- Ingresso: chiusura sopra il massimo delle 120 candele precedenti (20 giorni). Ordine all'apertura successiva.
- Uscita: chiusura sotto il minimo delle 60 candele precedenti (10 giorni). Nessun take profit.
- Stop fisso 10% dall'ingresso. Dopo uno stop serve un nuovo segnale.
- Quantità: rischio per trade / 10%. Con rischio 1% la posizione vale il 10% del conto. Un solo conto per le due monete.
- Costi andata e ritorno: 0,04% ottimistico (commissione pubblicata), 0,06% base, stress 0,14% più 0,03% al giorno per un eventuale costo di mantenimento (Vembit non ne parla).

## Come si decide
In-Sample 2018 - marzo 2024, costi base. Out-of-Sample (da aprile 2024) aperto solo se passano tutti:
1. guadagno medio per trade positivo con t > 2;
2. positivo su entrambe le monete e in entrambe le metà (2018-2020, 2021-marzo 2024);
3. Sharpe sopra il tenere fermo metà BTC e metà ETH;
4. Sharpe sopra il 95% di 500 versioni con gli stessi periodi dentro/fuori spostati a caso nel tempo;
5. almeno 8 varianti su 10 con guadagno positivo e Sharpe sopra il tenere fermo: ingresso 60/180/240, uscita 30/90/120, stop 5%/15%, candele da 1 ora e da 1 giorno con gli stessi giorni;
6. CAGR almeno 10% con calo entro il 35% a uno dei rischi 1/2/3/5%;
7. positivo anche con costi stress.

## Aggiunta prima di aprire l'Out-of-Sample (In-Sample: 7 criteri su 7)
Aprile 2024 - novembre 2026, una volta sola, partendo senza posizioni, dopo un ricalcolo indipendente che deve dare gli stessi trade. Passa se, a costi base: guadagno medio per trade positivo; Sharpe sopra il tenere fermo metà BTC e metà ETH; a rischio 2% CAGR almeno 10% con calo entro il 35%; meglio dell'80% delle versioni spostate a caso. Se passa: PAPER TRADE, mai capitale reale. Se fallisce anche un solo punto: NEEDS MORE TESTING, o REJECT se il guadagno medio è negativo. Nessuna modifica dopo.
