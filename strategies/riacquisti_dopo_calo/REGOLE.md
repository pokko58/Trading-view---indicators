# Riacquisti dopo un forte calo: regole fissate prima di vedere i risultati (26/12/2026)

File da usare: `riacquisti_quantconnect.py` (QuantConnect, piano gratuito). Solo test, nessun ordine reale.

## Perché dovrebbe funzionare
Dopo cattive notizie il mercato a volte esagera. Chi dirige la società conosce i conti meglio di noi: se dopo un forte calo usa i soldi dell'azienda per ricomprare le azioni, segnala che le ritiene sottovalutate. Peyer e Vermaelen (2009) collegano i rendimenti successivi ai riacquisti proprio a una reazione eccessiva alle cattive notizie.

**Motivi per dubitarne:** Fu e Huang (2016) trovano che l'effetto è sparito tra il 2003 e il 2012. Inoltre una società può ricomprare per altri motivi, per esempio compensare le azioni date ai dipendenti.

## Regole
| Passo | Regola |
|---|---|
| Universo | Azioni di società USA, anche poi delistate: almeno un anno di storia, prezzo >= 5 $, scambi medi >= 1 mln $/giorno |
| Calo | Prezzo almeno il 30% sotto il massimo delle ultime 52 settimane |
| Riacquisto | Nell'ultimo trimestre, azioni ricomprate meno azioni emesse >= 1% della capitalizzazione |
| Solidità | Utile netto degli ultimi 12 mesi positivo |
| Ingresso | Quando esce il bilancio trimestrale. Segnali nel fine settimana, ordine dopo la chiusura di lunedì, acquisto all'apertura di martedì |
| Portafoglio | 10.000, massimo 20 titoli da circa il 5%, niente leva, solo acquisti. Prima i riacquisti più grandi |
| Uscita | Dopo 252 giorni di borsa (12 mesi), oppure se la chiusura è 30% sotto l'ingresso (perdita di circa l'1,5% del capitale; un salto di prezzo può superarla) |
| Costi base per lato | Commissioni Interactive Brokers + 0,10% / 0,25% / 0,50% secondo quanto è scambiato il titolo |

Venti titoli invece di dieci: con operazioni di 12 mesi, dieci titoli darebbero troppo peso alla fortuna.

## Come si decide
In-Sample 2005-2019, Out-of-Sample 2020-2026. È circa la dodicesima idea provata: con **t > 3** la correzione per prove multiple copre fino a circa 18 tentativi.

Si apre l'Out-of-Sample solo se, In-Sample, tutti questi punti sono superati:
1. paniere `R BASE`: extra **netto** sull'universo positivo con t > 3;
2. riga `X BASE-CADUTI` 2005-2026 (nell'In-Sample contiene solo 2005-2019): i titoli caduti **con** riacquisti battono quelli caduti **senza**, con t > 2. È il punto che prova che conta il riacquisto e non il semplice rimbalzo;
3. extra netto positivo sia nel 2010-2014 sia nel 2015-2019;
4. almeno 7 degli 8 panieri vicini (calo20, calo40, riac0.5, riac2, 126g, liquide, piccole, grandi) con extra netto positivo;
5. il portafoglio batte almeno il 95% dei 200 portafogli a caso e ha uno Sharpe superiore a SPY;
6. controprova: `EMISSIONI` (caduti che emettono azioni) rende meno di `CADUTI`.

Out-of-Sample, una volta sola: extra netto positivo, `X` positivo, Sharpe superiore a SPY e portafoglio migliore del 90% di quelli a caso. Altrimenti REJECT.

## Quanto è pulito il 2005-2019
Nel test sugli utili il paniere dei titoli crollati aveva reso +2,3% annuo (t 1,4, non significativo). Avendolo visto, un semplice rimbalzo non sarebbe più un'ipotesi pulita su quegli anni. Per questo il criterio 2 misura solo la differenza dovuta ai riacquisti, mai vista prima.

## Limiti noti
- Si usano i riacquisti effettivi del bilancio, non gli annunci.
- La nazione della società è quella registrata oggi da Morningstar.
- Movimenti di un giorno sotto -75% o sopra +300% contano solo se confermati il giorno dopo. Un crollo dell'ultimo giorno prima del delisting può quindi sfuggire.
- Nei panieri un titolo delistato conta 0% dopo l'ultimo prezzo.
- Mancano MSCI World, tasse, cambio, walk-forward e Monte Carlo: si fanno solo se la strategia supera l'In-Sample.

## Controlli sul codice (dati finti, motore LEAN 2.5.18356)
- 167 eseguiti su 167 coincidono con l'apertura più o meno lo slippage.
- Con un vantaggio inserito apposta, `R BASE` lo rileva (t 6,1) e anche `X` (t 5,7).
- Senza vantaggio, su 6 serie casuali `R BASE` sta tra -0,4% e +1,4% annuo, sempre con t sotto 1.
- 4 prezzi sbagliati inseriti apposta sono stati scartati, 1 crollo vero è stato tenuto.
- Questi numeri provano il codice, non la strategia.
