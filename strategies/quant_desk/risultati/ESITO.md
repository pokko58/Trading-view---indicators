# Esito dei test con Vibe-Trading (02/01/2027): nessuna idea promossa

Regole fissate prima in `../REGOLE.md`. Periodo 2000-2018. Il 2019-2026 non e' stato aperto per queste sei idee.

## Controllo del motore: EMA 50/200 + RSI + ATR
| | Nostro simulatore | Vibe-Trading |
|---|---|---|
| 2000-2018, estrazione 0 | 5,5% l'anno, calo massimo -48,3% | 5,5%, -48,3% |
| 2000-2018, estrazione 1 | 3,2%, -47,8% | 3,2%, -47,8% |
| 2019-2026, estrazione 0 | 6,6%, -31,8% | 6,6%, -31,8% |

Media di 20 estrazioni (nostro simulatore, uscite controllate in chiusura): 4,6% e 5,2%. Il test originale con stop nella giornata dava 4,1% e 5,4%. Verdetto confermato.
Il suo Sharpe e' piu' alto del nostro perche' non toglie il rendimento dei titoli di Stato.

## Le sei idee, 2000-2018
| Idea | Extra netto annuo (gruppo 20%) | t | 2000-09 | 2010-18 | 30 titoli: CAGR | Sharpe | Calo massimo | Batte i portafogli a caso | Deflated Sharpe | Criteri |
|---|---|---|---|---|---|---|---|---|---|---|
| RIMBALZO | -0,7% | -0,4 | -0,8% | -0,6% | 5,9% | 0,29 | -76% | 33% | 0% | 1 su 7 |
| CALME | -2,6% | -1,0 | -3,1% | -2,0% | 9,7% | 0,63 | -32% | 67% | 0% | 0 su 7 |
| MASSIMI | -4,3% | -2,0 | -6,2% | -2,2% | 5,1% | 0,29 | -50% | 0% | 0% | 0 su 7 |
| POCO SCAMBIATE | +4,3% | 1,9 | +7,5% | +0,6% | 13,3% | 0,62 | -57% | 99,5% | 45% | 5 su 7 |
| NO LOTTERIA | -0,1% | -0,1 | +0,2% | -0,5% | 11,6% | 0,59 | -58% | 99,5% | 1% | 3 su 7 |
| TUTTE INSIEME | -0,8% | -0,4 | -0,4% | -1,2% | 11,4% | 0,68 | -46% | 98% | 0% | 2 su 7 |
| SPY | | | | | 4,8% | 0,26 | -55% | | | |
| 30 titoli a caso (mediana) | | | | | 6,5%-9,3% | | | | | |

Gli stessi sei portafogli nel motore di Vibe-Trading danno lo stesso CAGR (scarto massimo 0,01 punti).

## Lettura
- I rendimenti assoluti sono gonfiati: tutti i 615 titoli con prezzi sono ancora quotati oggi. Mancano le societa' fallite o acquisite. Per questo anche 30 titoli a caso battono SPY. Conta l'extra sui membri, non il CAGR.
- POCO SCAMBIATE e' la migliore, ma quasi tutto il vantaggio e' nel 2000-2009 ed e' proprio l'idea che le societa' sparite aiutano di piu'. Il suo portafoglio fa solo 95 vendite in 19 anni. Dei portafogli a caso di confronto, 239: il paragone non e' perfetto.
- Avvisi: oltre il 60% del guadagno viene dalle fasi di rialzo per tutte e sei. Togliere le 5 operazioni migliori costa dall'8% al 21% dell'utile. Il margine di errore dello Sharpe di RIMBALZO e MASSIMI comprende lo zero.

## Le verifiche interne di Vibe-Trading non bastano
Su POCO SCAMBIATE, NO LOTTERIA e TUTTE INSIEME danno tutte esito positivo: p del rimescolamento 0,00, Sharpe sopra zero, 5 finestre su 5 positive. Non confrontano la scelta dei titoli con titoli a caso, e non contano quante idee si sono provate.

## Limiti
Il suo comando standard ricalcola la strategia giorno per giorno ed e' troppo lento con 600 titoli: e' stato usato direttamente il suo motore azioni USA, con i segnali calcolati una volta. Che i segnali non guardino al futuro e' stato controllato a parte su una data, ricalcolandoli senza i dati successivi, per le cinque idee singole. Mancano MSCI World, tasse, cambio, walk-forward con nuova scelta dei parametri: si fanno solo su un'idea promossa.

## Rifare il test
Con `vibe-trading-ai==0.1.21 numba`, e `motore.py`, `membri_sp500.csv` (come `membri.csv`) e `scarica.py` di `../ema_rsi_pullback/`:
`scarica.py membri.csv px`, `dati.py`, `ema.py 0 0`, `idee.py strev r_strev.json` (e le altre), `ponte.py strev`, `leggi.py`.
