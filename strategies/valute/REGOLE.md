# Strategia sulle valute: regole fissate prima di vedere i risultati (01/01/2027)

Solo test, nessun ordine reale. Codice: `valute.py`.

## Perché potrebbe funzionare
- **Trend:** banche centrali e flussi commerciali muovono i cambi lentamente, e chi si copre segue il movimento.
- **Carry:** chi compra valute ad alto interesse finanziandosi con quelle a basso interesse incassa la differenza come premio per il rischio di crolli improvvisi.
- **Motivi per dubitarne:** un cambio, a differenza di un'azione, non produce utili: tenuto fermo non rende quasi nulla. Sono effetti pubblicati da decenni, quindi possono essersi ridotti.

## Regole
| Passo | Regola |
|---|---|
| Dati | Cambi giornalieri Federal Reserve (H.10), tassi ufficiali delle banche centrali |
| Universo | EUR, GBP, JPY, CHF, CAD, AUD, NZD, NOK, SEK contro dollaro: tutte, sempre |
| Trend | Media dei segni delle variazioni a 21, 63 e 252 giorni. Positivo = compra, negativo = vendi |
| Carry | Le 3 valute con tasso più alto comprate, le 3 con tasso più basso vendute |
| Combinata (**principale**) | Metà trend, metà carry |
| Quantità | Ogni valuta divisa per la sua volatilità a 60 giorni; totale portato al 15% di volatilità annua (covarianza a 120 giorni); esposizione massima 5 volte il capitale |
| Quando | Decisione ogni venerdì, esecuzione al cambio del giorno lavorativo dopo |
| Rendimento | Variazione del cambio + differenza dei tassi + tasso USA sul capitale fermo |
| Costi | Base 0,03% per lato e 0,5% annuo sull'esposizione; ottimistico 0,01% e 0; stress 0,06% e 1,5% (ipotesi) |

## Come si decide
In-Sample 1999 - giugno 2018 (70%), Out-of-Sample luglio 2018 - dicembre 2026 (30%), chiuso. Si apre, una volta sola, solo se la combinata, con costi base, passa tutto:
1. rendimento oltre il tasso USA con t > 2,4 (tre versioni provate);
2. CAGR almeno 10% e sopra SPY con dividendi, Sharpe sopra SPY;
3. calo massimo entro il 35%;
4. positiva sia nel 1999-2008 sia nel 2009-2018;
5. almeno 8 varianti vicine su 10 positive e con Sharpe sopra SPY;
6. Sharpe sopra il 95% delle versioni con segnali spostati a caso nel tempo;
7. positiva anche con costi stress e senza la valuta migliore.

Trend e carry da soli sono riportati, ma non possono sostituire la combinata dopo aver visto i risultati.
Out-of-Sample: stessi punti 2 e 3. Se fallisce REJECT. Mai capitale reale.

## Precisazioni aggiunte prima di calcolare carry e combinata (01/01/2027)
- Il sito con i tassi ufficiali (BRI) non risponde. Uso i tassi interbancari a 3 mesi mensili (OCSE, tramite FRED), più vicini a ciò che si paga davvero. Per il Giappone prima di aprile 2002 il tasso a brevissimo. Ogni media mensile si usa solo dal mese successivo.
- Era già stato visto, senza tassi, il trend da solo: -1,6% annuo In-Sample.
- Le 10 varianti vicine: trend corto (10/42/126), trend lungo (63/126/252), trend solo 252, carry con 2 valute, carry con 4, volatilità a 120 giorni, covarianza a 60, decisione ogni 4 settimane, esecuzione un giorno dopo, senza NOK e SEK.
