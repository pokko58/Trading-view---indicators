# Esito: REJECT (01/01/2027)

Criterio fissato prima in `../REGOLE.md`. Solo In-Sample (cripto 2018 - marzo 2024, euro e oro 2020 - 2024). L'Out-of-Sample non è stato aperto.

## Configurazione centrale (bande 20/2, squeeze 120, finestra 10, stop 1%, rischio 1%)
| Mercato | Trade | Win rate | Medio per trade senza costi | Con costi base | CAGR base | Calo massimo | CAGR con i soli costi pubblicati da Vembit |
|---|---|---|---|---|---|---|---|
| BTC | 1.753 | 24% | +0,018% | -0,042% | -13,1% | -69% | -8,0% |
| ETH | 1.728 | 27% | +0,002% | -0,058% | -17,0% | -76% | -12,3% |
| EUR (EURUSDT) | 841 | 31% | +0,004% | -0,006% | -1,1% | -10% | +0,1% |
| Oro (PAXG) | 788 | 21% | -0,070% | -0,090% | -15,2% | -51% | -13,6% |

## Criteri
| # | Criterio | Esito |
|---|---|---|
| 1 | medio positivo, t > 2 | NO: -0,049% per trade, t -3,1 |
| 2 | positivo in 3 mercati su 4 | NO: 0 su 4 |
| 3 | meglio del 95% delle direzioni a caso | NO: 51° percentile, come una moneta. Anche la strategia invertita dà lo stesso risultato |
| 4 | positivo in entrambe le metà | NO: negativo in entrambe |
| 5 | 80% delle vicine positive | NO: 0 su 16 |
| 6 | CAGR almeno 10%, calo entro 35% | NO |

## Griglia (3.456 combinazioni per mercato, contate quelle con almeno 100 trade)
- Positive con costi base: BTC 10%, ETH 39%, EUR 6%, oro 7%.
- BTC, EUR e oro: la combinazione migliore non supera quello che si trova per caso cercando tra 288 combinazioni con direzione casuale.
- ETH fa eccezione: con bande lente (50) e squeeze lungo (300) il t senza costi arriva a 4,1, contro 3,5 al 95° percentile del caso. Non basta: è stata trovata dopo, in 1 mercato su 4, e il guadagno è quasi tutto nel 2018-2021 (2022 negativo, 2023 +0,13% per trade contro +0,89% nel 2018). La stessa combinazione su BTC perde dal 2022 e senza i 10 trade migliori è negativa.
- Walk-forward: scegliendo ogni anno la migliore dei 2 anni prima, 2023 e 2024 sono negativi in tutti e 4 i mercati.

## Il test a 7/30/90 giorni
La configurazione centrale perde sul lungo periodo, eppure un test di 90 giorni preso a caso mostra un guadagno circa 1 volta su 3 su BTC, ETH ed EUR.

## Limiti
- La formula e i valori predefiniti di Vembit non sono noti: la configurazione centrale è la nostra, la griglia copre buona parte degli intervalli ammessi.
- PAXG è un cattivo sostituto dell'oro a 15 minuti: poco liquido, il prezzo rimbalza tra denaro e lettera. Il risultato sull'oro va preso con cautela. Senza oro la conclusione non cambia (medio base circa -0,042% per trade).
- I costi pubblicati da Vembit sono stati letti dopo aver fissato i nostri, e coincidono in pratica con lo scenario ottimistico (oro 0,20 $, EUR/USD 0,3 pip, cripto 0,02% per lato). Nessun costo overnight considerato.
- Monte Carlo, confronto con gli indici e stress sui fondamentali non eseguiti: inutili se il guadagno medio per trade è negativo.
