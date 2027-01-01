# Vendite a sconto: regole fissate prima di vedere i risultati (01/01/2027)

File: `vendite_quantconnect.py` (QuantConnect, piano gratuito). Solo test, nessun ordine reale.

## Perché dovrebbe funzionare
Il mercato paga poco le società con margini bassi o in difficoltà, a volte troppo poco. Se i margini tornano normali, utili e prezzo salgono insieme. Nello studio sui titoli vincenti è stato l'unico criterio su 17 a reggere (probabilità x1,52 nel 2000-2004, x1,31 nel 2009-2014).

**Motivi per dubitarne:** è un effetto noto da decenni; molte di queste società sono economiche per buone ragioni; nella verifica il vantaggio era di circa 2 punti l'anno prima dei costi.

## Regole
| Passo | Regola |
|---|---|
| Universo | Azioni di società USA, anche poi delistate: un anno di storia, prezzo >= 5 $, scambi medi >= 1 mln $/giorno |
| Criterio | Vendite dell'ultimo bilancio / capitalizzazione. Oltre 15 è un dato sospetto: escluso |
| Quando | Una revisione all'inizio, poi una l'anno a fine aprile |
| Acquisto | Nel 20% più a sconto, dal più conveniente, fino a 30 titoli, massimo 7 per settore |
| Quantità | Circa il 3,3% del capitale per titolo, senza leva |
| Uscita | Alla revisione, se il titolo non è più nel 40% più a sconto. Non si vende solo perché è salito |
| Limite | Chi supera il 10% del capitale viene ridotto una volta l'anno |
| Stop | Nessuno nel portafoglio; provato a parte (-30%) |
| Costi per lato | Commissioni Interactive Brokers + 0,10% / 0,25% / 0,50% secondo gli scambi |

Con 30 titoli, uno che va a zero costa circa il 3,3% del capitale. In una crisi però scendono tutti insieme.

## Come si decide
**In-Sample 2001-2019.** Anni in gran parte già visti nello studio: un buon risultato qui NON è una prova. Serve a scartare la strategia se non regge ai costi e con soli 30 titoli. Si apre il 2020-2026 solo se:
1. paniere `BASE 20%`: extra netto sull'universo positivo con t > 2;
2. extra netto positivo sia nel 2001-2009 sia nel 2010-2019;
3. strategia: CAGR almeno 10%, superiore a SPY, e Sharpe superiore a SPY;
4. la copia simulata batte almeno il 90% dei 200 portafogli a caso;
5. almeno 5 dei 6 panieri vicini (10%, 30%, grandi, piccole, senza finanza, con stop) con extra netto positivo;
6. controprova: `CARE 20%` rende meno dell'universo.

**Out-of-Sample 2020-2026, una volta sola.** Extra netto di `BASE 20%` positivo; CAGR almeno 10%, CAGR e Sharpe superiori a SPY; batte almeno l'80% dei portafogli a caso. Se passa: paper trading, mai capitale reale. Altrimenti REJECT. Dopo averlo visto non si cambia niente.

In 7 anni un vantaggio di 2 punti l'anno non si distingue dalla fortuna: anche un esito positivo sarebbe un indizio, non una prova.

## Limiti noti
- Lo studio ha provato il 20% più a sconto tutto insieme. Scegliere i 30 più estremi è un passo in più, mai provato.
- Le azioni che costano più della quota (circa 320 $ all'inizio) vengono saltate.
- Nazione e settore possono essere quelli attribuiti oggi; l'8-10% dei titoli non ha settore e conta come un settore unico.
- I panieri usano i prezzi di chiusura; un titolo delistato resta all'ultimo prezzo. Un crollo dell'ultimo giorno può sfuggire.
- MSCI World è l'ETF URTH, disponibile solo dal 2012. Mancano tasse, cambio, walk-forward e Monte Carlo: si fanno se supera l'In-Sample.

## Controlli sul codice (dati finti, motore LEAN 2.5.18356)
- 102 ordini eseguiti in due serie: 89 all'apertura più o meno lo slippage previsto, 13 all'ultimo prezzo di società delistate. I 30 titoli iniziali coincidono con un calcolo separato.
- Con un vantaggio inserito apposta il paniere lo rileva (t 8,6). In 11 serie senza vantaggio il t sta tra -1,9 e +1,4.
- Questi numeri provano il codice, non la strategia.
