# Azioni meno scambiate su QuantConnect: regole fissate prima dei risultati (02/01/2027)

File: `meno_scambiate_quantconnect.py`. Solo studio, nessun ordine: il grafico resta piatto.

## Perche' si riprova
Con Vibe-Trading, sull'S&P 500 2000-2018, l'idea ha dato +4,3% l'anno (t 1,9): 5 criteri su 7, non promossa. Quei dati contenevano solo societa' ancora quotate oggi, e qui questo pesa molto. QuantConnect include le societa' sparite. E' una riprova piu' severa su anni in parte gia' visti, non una prova nuova.

**Perche' dovrebbe funzionare:** chi compra azioni difficili da rivendere chiede un prezzo piu' basso (Amihud 2002). **Perche' no:** potrebbe essere solo l'effetto delle societa' piu' piccole, i costi veri possono mangiarsi il premio, e dal 2010 nella prima prova era quasi sparito.

## Regole
- Misura: media di |rendimento del giorno| / dollari scambiati, ultimi 21 giorni di borsa. Alta = poco scambiata.
- Azioni di societa' USA, anche poi delistate, un anno di storia, prezzo >= 5 $, scambi medi >= 1 mln $/giorno.
- Due versioni, giudicate separatamente:
  - **GRANDI**: le 500 societa' di maggior valore in quel momento (simile all'S&P 500). E' la riprova vera e propria.
  - **TUTTE**: tutto l'universo, dove il premio dovrebbe essere piu' forte e i costi piu' alti.
- Revisione ogni mese: segnale alla chiusura del primo giorno di borsa, acquisto alla chiusura del giorno dopo.
- Gruppo `20%`: il quinto meno scambiato in parti uguali. `30 titoli`: 10.000 $, massimo 7 per settore, si vende chi esce dal 40% meno scambiato, 1 $ a ordine.
- Costi per lato secondo gli scambi medi al giorno: oltre 20 mln 0,10%; 5-20 mln 0,25%; 2-5 mln 0,50%; 1-2 mln 1,00%.
- Societa' sparite: chi non ha un prezzo il giorno della revisione mensile si chiude all'ultimo. Se l'ultimo prezzo era sotto 5 $ o meno della meta' di un anno prima, si toglie un altro 30% (perdita tipica di chi viene escluso dal listino, Shumway 1997). Se il titolo ricompare la perdita si annulla. Vale anche per il confronto.

## Criteri, 2001-2018: servono tutti e sette
1. extra netto del gruppo 20% sul proprio universo in parti uguali senza costi, con **t > 3** (Newey-West, 3 mesi)
2. extra positivo nel 2001-2009 e nel 2010-2018
3. almeno 3 varianti vicine su 4 positive (10%, 30%, revisione ogni 3 mesi, misura su 63 giorni)
4. `30 titoli`: CAGR >= 10%, CAGR e Sharpe sopra SPY, meglio del 95% di 200 portafogli a caso dello stesso universo
5. extra positivo a costi doppi
6. il quinto piu' scambiato (`coda`) rende meno dell'universo
7. Deflated Sharpe dell'extra > 95% contando 52 prove

Avvisi, non criteri: `NEUTRO` (stessa misura, ma dentro cinque fasce di dimensione: se l'extra sparisce era solo effetto delle piccole), margine di errore dello Sharpe, quota di utile dei 5 titoli migliori, oltre il 60% del guadagno in una sola fase di mercato.

## Dopo
Se passa una versione, diventa una strategia con ordini e si prova **una volta sola** sul 2019-2026. Se passano tutte e due si prende quella con il t piu' alto. Se non passa nessuna il 2019-2026 resta chiuso e l'idea e' scartata, senza scegliere una variante vista dopo. Mancano MSCI World, tasse, cambio, walk-forward e Monte Carlo: solo sull'idea promossa.

## Limiti
I portafogli a caso cambiano poco e pagano meno costi: il confronto e' severo. Il 30% di perdita alla sparizione e' una stima. I costi sono stime, non prezzi denaro/lettera reali. Il settore puo' essere quello attribuito oggi.

## Controlli sul codice (dati finti, non provano l'idea)
`controlli/prova.py SEME VANTAGGIO`: 700 titoli finti, 2001-2018, circa 115 spariti. Senza vantaggio: 3 serie, 6 giudizi, nessuna promossa. Con un vantaggio del 12% l'anno inserito apposta: promosse entrambe le versioni. Misura ricalcolata a parte: uguale. Titoli spariti: tutti chiusi.
Il file usa gli stessi comandi di QuantConnect di `gara_quantconnect.py`, che la' ha gia' funzionato, ma non e' ancora stato eseguito su QuantConnect.
