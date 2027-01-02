# Test con Vibe-Trading (QUANT DESK): regole fissate prima dei risultati (02/01/2027)

Motore: Vibe-Trading 0.1.21 (`vibe-trading-ai`), nel cloud. Segnali: le formule della sua libreria "academic". Dati: nostri (membri storici S&P 500 + Yahoo), perche' la sua lista S&P 500 contiene solo le societa' di oggi.

## Parte 1: controllo del motore
EMA 50/200 + RSI + ATR rifatta nel suo motore. Il motore non gestisce stop e target dentro la giornata: qui si controllano in chiusura e si esce all'apertura dopo. Il confronto giusto e' con il nostro simulatore usato con la stessa regola di uscita.

## Parte 2: idee (segno deciso prima, dal lavoro pubblicato)
| Nome | Si comprano le azioni che... | Ragione | Dubbio |
|---|---|---|---|
| RIMBALZO (`strev`) | sono scese di piu' nell'ultimo mese | chi vende in fretta paga chi compra | molti scambi; parente dell'RSI(2) gia' provato |
| CALME (`bab`) | si muovono meno del mercato | chi non puo' indebitarsi paga troppo le azioni agitate | nei mercati al rialzo resta indietro |
| MASSIMI (`high52w`) | sono vicine al massimo di 52 settimane | chi guarda il massimo reagisce tardi alle buone notizie | parente del momentum, gia' fallito |
| POCO SCAMBIATE (`illiq`) | sono meno liquide | premio per la fatica a vendere | nell'S&P 500 sono tutte liquide |
| NO LOTTERIA (`retskew`) | non hanno avuto salti improvvisi verso l'alto | chi cerca il colpo grosso paga troppo | effetto piccolo |
| TUTTE INSIEME | media delle cinque classifiche | segnali diversi sbagliano in momenti diversi | due idee sono quasi opposte |

Regole: membri dell'S&P 500 quel giorno; classifica a fine mese; acquisto all'apertura dopo.
- Gruppo `20%`: quinto migliore in parti uguali, 0,10% per lato.
- `30 titoli`: 10.000 dollari, 1/30 ciascuno; si vende chi esce dal 40% migliore o dall'indice; 0,05% per lato + 1 $ a ordine. Eseguito dal motore di Vibe-Trading.

## Criteri, 2000-2018, servono tutti
1. extra netto del gruppo 20% sui membri in parti uguali (senza costi) con t > 3 (Newey-West, 3 mesi)
2. extra positivo nel 2000-2009 e nel 2010-2018
3. almeno 3 varianti vicine su 4 positive (10%, 30%, revisione a meta' mese, revisione ogni 3 mesi)
4. `30 titoli`: CAGR >= 10%, CAGR e Sharpe sopra SPY con dividendi, meglio del 95% di 200 portafogli a caso che scambiano altrettanto
5. extra positivo a costi doppi
6. il quinto peggiore rende meno dei membri
7. Deflated Sharpe dell'extra > 95% contando 50 prove (quelle gia' fatte nel progetto piu' queste, per eccesso)

Avvisi, non criteri: margine di errore dello Sharpe, guadagno senza le 5 operazioni migliori, oltre il 60% del guadagno da una sola fase di mercato.

Il 2019-2026 si apre una volta sola e solo per l'idea promossa (la piu' alta per t se sono piu' di una). Se non passa nessuna resta chiuso.

## Limiti noti
Yahoo non ha circa il 27% delle presenze storiche, soprattutto societa' fallite o acquisite: aiuta soprattutto RIMBALZO e POCO SCAMBIATE. Mancano tasse e cambio. Le idee sui bilanci non si possono rifare qui: la SEC rifiuta questo ambiente, e sono gia' state provate su QuantConnect.
