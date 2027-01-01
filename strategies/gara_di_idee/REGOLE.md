# Gara di idee: regole fissate prima di vedere i risultati (01/01/2027)

File: `gara_quantconnect.py` (QuantConnect, piano gratuito). Solo studio: non compra niente, il grafico resta piatto.

## Le sei idee e perché dovrebbero funzionare
| Nome nel log | Si comprano le azioni che... | Ragione | Motivo per dubitarne |
|---|---|---|---|
| MOMENTUM | sono salite di più da 12 mesi fa a 1 mese fa | le buone notizie entrano nei prezzi lentamente | crolli violenti dopo le crisi (2009); molti scambi |
| SETTORI | stanno nei rami d'industria saliti di più | gli investitori capiscono tardi i cambiamenti di un intero ramo | tante posizioni simili tra loro |
| CASSA | incassano più soldi degli utili che dichiarano | gli utili senza incassi spesso poi spariscono | effetto pubblicato da decenni |
| MIGLIORA | hanno l'utile operativo del trimestre in crescita su un anno prima, rispetto alla dimensione | la crescita futura degli utili è ciò che i titoli vincenti avevano in comune | la sorpresa sugli utili, idea simile, è già fallita |
| SCONTO SALE | costano poco rispetto alle vendite E stanno già salendo (media delle due classifiche) | evita le società economiche che continuano a scendere. È l'idea di Luca: valutazione più conferma tecnica | prezzo/vendite da solo è già fallito dal 2010 |
| TRE INSIEME | prezzo/vendite, momentum e utile lordo su attivo (media delle tre classifiche) | segnali diversi sbagliano in momenti diversi | è la più complessa |

## Regole comuni
- Universo: azioni di società USA, anche poi delistate, un anno di storia, prezzo >= 5 $, scambi medi >= 1 mln $/giorno.
- Revisione a inizio marzo, giugno, settembre, dicembre. Acquisto alla chiusura del giorno dopo il segnale.
- Gruppo principale `20%`: il quinto migliore in parti uguali. Costi per lato 0,10% / 0,25% / 0,50% secondo gli scambi.
- `30 titoli`: portafoglio realistico da 10.000, massimo 7 per settore, si vende chi esce dal 40% migliore, 1 $ a ordine.
- CASSA e MIGLIORA escludono la finanza, dove quei numeri non hanno lo stesso significato.

## Come si decide (2001-2019): servono tutti e sei
1. gruppo `20%`: extra netto sul mercato comprabile (`UNIVERSO`, in parti uguali) con **t > 3**;
2. extra positivo sia nel 2001-2009 sia nel 2010-2019;
3. almeno 3 varianti vicine su 4 positive (10%, 30%, solo grandi, mesi spostati);
4. `30 titoli`: CAGR >= 10%, CAGR e Sharpe sopra SPY, meglio del 95% di 200 portafogli a caso;
5. extra positivo anche con costi doppi;
6. controprova: il quinto peggiore (`coda`) rende meno del mercato.

Un'idea con dati presenti in media su meno del 50% dei titoli non viene giudicata.

**Perché t > 3:** con circa 20 idee già provate più queste 6, con t > 2 almeno una passerebbe facilmente per fortuna.
Il prezzo è che un vantaggio vero ma piccolo (2-3 punti l'anno) può essere scartato: "non promossa" vuol dire "non dimostrata".

Se passa più di un'idea si prende solo quella con il t più alto. Diventa una strategia completa con ordini, provata **una volta sola** sul 2020-2026. Al massimo porta al paper trading. Se non passa nessuna, il 2020-2026 resta chiuso e non si sceglie una variante vista dopo.

## Limiti noti
- Il 2001-2019 non è nuovo: prezzo/vendite è stato scelto su questi anni, e nello studio sui titoli vincenti momentum e utile lordo erano deboli tenendo i titoli 5 anni (x0,93 e x1,12). Qui la durata è diversa. Le idee che li usano partono quindi da dati in parte già visti.
- Settore e ramo d'industria possono essere quelli attribuiti oggi. Un titolo delistato resta all'ultimo prezzo: un crollo dell'ultimo giorno può sfuggire.
- Mancano MSCI World, tasse, cambio, walk-forward e Monte Carlo: si fanno solo sull'idea promossa.
- I portafogli a caso scambiano poco, quindi pagano meno costi: il confronto è severo con le idee.

## Idee lasciate fuori
- Riacquisti + dirigenti insieme: da soli hanno t 0,6 e 0,2. Se fossero indipendenti, insieme darebbero circa 0,6.
- Società tolte da un indice o separate da un gruppo: servono elenchi storici affidabili e gratuiti, ancora da trovare.

## Controlli sul codice (dati finti, non provano le idee)
- Il file completo gira nel motore LEAN 2.5.18356 senza errori (prova ridotta: 130 titoli, 2001-2004).
- Segnale e gruppo MOMENTUM ricalcolati a parte: stesso risultato.
- Vantaggio inserito apposta in MOMENTUM, CASSA e MIGLIORA: trovato ogni volta (t 17, 5 e 4,7). In 6 serie senza vantaggio, 36 prove, nessuna promossa e t massimo 0,4.
