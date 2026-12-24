# Strategia fondamentale: regole fissate prima di vedere i risultati (24/12/2026)

File da usare: `fondamentale_quantconnect.py` (QuantConnect, piano gratuito).

## Regole
| Passo | Regola |
|---|---|
| Universo | Azioni USA, anche poi delistate: prezzo > 5 $, capitalizzazione > 1 mld, scambi > 5 mln $/giorno. Escluse banche e immobiliari. Selezione il primo giorno di borsa del mese |
| Filtri | ROIC > 15%, crescita ricavi 5 anni > 8%, margine FCF > 10%, debito netto/EBITDA < 2, P/E < 20, FCF yield > 5%. Se manca un dato necessario il titolo è scartato |
| Fair value | 40% DCF sul FCF (tasso 9%, crescita max 15% che scende al 2,5% in 10 anni), 30% multipli storici a 5 anni, 30% multipli dei concorrenti (P/E, P/FCF, EV/EBIT) |
| Ingresso | Sconto >= 25% sul fair value e conferma tecnica (varianti A, B, C, D, M). Ordine all'apertura successiva |
| Rischio | Stop = 1/3 del guadagno atteso, guadagno atteso massimo 60% (quindi stop massimo -20%). 1% del capitale a rischio |
| Portafoglio | 10.000, massimo 10 titoli, 10% per titolo, 4 per settore |
| Uscita | Fair value (aggiornato ogni mese), stop, 12 mesi, oppure tesi rotta: ROIC < 10%, margine FCF < 5%, debito/EBITDA > 3, crescita < 4% |
| Costi base | Commissioni Interactive Brokers + 0,10% di slippage per lato |

Aggiunte di Claude, non presenti nell'idea originale: tetto del 60%, massimo 4 per settore, pausa di 90 giorni dopo uno stop, soglie della "tesi rotta".

## Come si decide
- In-Sample 2004-2019 (70%), Out-of-Sample 2020-2026 (30%). L'Out-of-Sample si apre una volta sola, alla fine, su una sola versione.
- Si passa all'Out-of-Sample solo se, In-Sample: alpha su SPY con t > 2; paniere FILTRI+SCONTO meglio dell'universo con t > 2; almeno 10 dei 12 panieri con soglie "largo/stretto" meglio dell'universo.
- Con 5 varianti tecniche provate, la migliore deve avere t > 2,6 (correzione per prove multiple).
- Out-of-Sample: alpha positivo e Sharpe superiore a SPY. Altrimenti REJECT.

## Limiti noti
- I depositi di bilancio prima del 2013 a volte non hanno data: QuantConnect usa +45 giorni.
- Settore e gruppo industriale sono quelli di oggi, non quelli dell'epoca.
- Il ROIC di Morningstar usa l'utile netto, non il NOPAT.
- Non esiste una lista "aziende AI" valida nel 2004: sceglierla oggi (es. NVIDIA) falserebbe il test. Si usano tutte le azioni e si misura a parte la tecnologia.
- La liquidità non investita rende 0. Mancano ancora banche, oro, MSCI World, tasse, walk-forward, Monte Carlo.
- Nei panieri un titolo delistato conta 0% nell'ultimo mese.

## Controlli fatti sul codice
Eseguito sul motore LEAN 2.5.18356 con dati finti: tutti gli eseguiti confrontabili coincidono con l'apertura del giorno più slippage; i panieri coincidono con un ricalcolo indipendente; senza vantaggio nei dati l'alpha non è significativo (t -0,8), con un vantaggio inserito apposta viene rilevato (t 6,9). Questi numeri provano il codice, non la strategia.
