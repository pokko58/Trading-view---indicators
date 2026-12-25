# Sorpresa sugli utili: regole fissate prima di vedere i risultati (25/12/2026)

File da usare: `sorpresa_utili_quantconnect.py` (QuantConnect, piano gratuito). Solo test, nessun ordine reale.

## Perché dovrebbe funzionare
Quando una società pubblica utili migliori del previsto, parte degli investitori reagisce in ritardo e il prezzo può continuare a salire per settimane. È un effetto documentato (post-earnings announcement drift). Con 1.000 € per titolo si possono comprare anche società piccole, dove i grandi fondi faticano a operare.

**Motivo per dubitarne:** Martineau (2022) trova che l'effetto è sparito dalle società non piccolissime entro il 2006. Per questo il periodo dal 2010 in poi ha un criterio a parte.

## Regole
| Passo | Regola |
|---|---|
| Universo | Azioni USA, anche poi delistate: prezzo >= 5 $, scambi medi >= 1 mln $/giorno |
| Balzo | In un giorno il titolo supera il mercato di almeno 3 volte la sua volatilità normale, con scambi almeno 3 volte la media a 50 giorni |
| Utili | Esce un nuovo bilancio trimestrale con utile netto superiore allo stesso trimestre di un anno prima |
| Segnale DOPPIO (principale) | Bilancio migliore, preceduto da un balzo negli ultimi 35 giorni di borsa, e prezzo ancora sopra il livello pre-balzo |
| Segnale SHOCK | Solo il balzo, nell'ultima settimana |
| Segnale UTILI | Solo il bilancio, con aumento dell'utile >= 0,5% della capitalizzazione |
| Ingresso | Segnali calcolati nel fine settimana, ordine dopo la chiusura di lunedì, acquisto all'apertura di martedì |
| Portafoglio | 10.000, massimo 10 titoli, circa 10% ciascuno, niente leva, solo acquisti. Se i segnali sono troppi, prima i più forti |
| Uscita | Dopo 60 giorni di borsa, oppure se la chiusura è 20% sotto l'ingresso (perdita di circa il 2% del capitale; un salto di prezzo può superarla) |
| Costi base per lato | Commissioni Interactive Brokers + 0,10% / 0,25% / 0,50% secondo quanto è scambiato il titolo. Ottimistico: metà. Stress: doppio |

## Come si decide
In-Sample 2005-2019, Out-of-Sample 2020-2026. Contando le circa 10 idee già provate e le 3 varianti di questa, la soglia sale da t > 2 a **t > 3**.

Si apre l'Out-of-Sample solo se, In-Sample, la variante DOPPIO supera tutti questi punti:
1. paniere `D BASE`: extra **netto** sull'universo positivo con t > 3;
2. l'extra netto è positivo sia nel 2010-2014 sia nel 2015-2019;
3. almeno 8 dei 10 panieri `D` vicini (z2, z4, vol2, vol5, 20g, 120g, 0.2%, liquide, piccole, grandi) hanno extra netto positivo;
4. il portafoglio batte almeno il 95% dei 200 portafogli con titoli a caso e ha uno Sharpe superiore a SPY;
5. controprova: il paniere `NEGATIVO` (crollo + utili in calo) rende meno dell'universo.

SHOCK e UTILI servono a capire da dove viene l'effetto. Se DOPPIO fallisce e una di loro supera t > 3, serve comunque una nuova conferma.

Out-of-Sample, una volta sola: extra netto positivo, Sharpe superiore a SPY e portafoglio migliore del 90% di quelli a caso. Altrimenti REJECT.

## Limiti noti
- Manca la stima degli analisti: la sorpresa è misurata rispetto a un anno prima.
- Il balzo non è collegato con certezza agli utili: può dipendere da un'altra notizia vicina.
- Alcuni depositi vecchi non hanno data: QuantConnect la stima a +45 giorni.
- Nei panieri un titolo delistato conta 0% dopo l'ultimo prezzo.
- I portafogli a caso comprano e vendono in chiusura, quello vero all'apertura successiva.
- Mancano ancora MSCI World, tasse, cambio euro/dollaro, walk-forward e Monte Carlo: si fanno solo se la strategia supera l'In-Sample.

## Controlli sul codice (dati finti, motore LEAN 2.5.18356)
- 309 eseguiti su 309 coincidono con l'apertura più o meno lo slippage.
- Con un vantaggio inserito apposta (circa 38% annuo) il paniere `D BASE` lo rileva: 34,4%, t 18,2.
- Senza vantaggio, su 12 serie casuali l'extra medio di `D BASE` è -0,25% annuo (errore 0,6%): zero, come deve.
- Questi numeri provano il codice, non la strategia.
