# Osservazione dal vivo, senza soldi (regole fissate il 01/01/2027, prima del primo segnale)

- **Strategia:** esattamente quella di `REGOLE.md`, costi base 0,30% per lato. Niente modifiche durante l'osservazione. Se si cambia una regola, si riparte da zero.
- **Partenza:** decisione di domenica 3 gennaio 2027, acquisto virtuale lunedì 4 gennaio 2027, capitale finto 10.000.
- **Ogni martedì** lo script `dal_vivo.py` scarica i prezzi e aggiunge una riga per moneta a `dal_vivo/registro.csv`. Le righe già scritte non si modificano. `dal_vivo/valori.csv` confronta strategia, paniere sempre dentro, Bitcoin e SPY con dividendi.
- **Resoconto a Luca** ogni 4 settimane, oppure subito se c'è un problema.

## Come si giudica
| Quando | Regola |
|---|---|
| In ogni momento | Calo massimo oltre il 35%: si chiude, REJECT |
| Dopo 52 settimane | Solo un controllo: dati completi, costi e turnover simili al test. Nessun verdetto sul rendimento |
| Dopo 104 settimane | Alfa su paniere e Bitcoin non positivo, oppure Sharpe sotto SPY: REJECT |
| Dopo 104 settimane, se positivo | Si continua. Promossa solo se l'alfa dei soli dati nuovi ha t > 2 |

**Quanto ci vorrà:** se il vantaggio vero fosse il 6% l'anno del test, con la stessa variabilità servirebbero circa 12 anni per arrivare a t 2. Due anni bastano quindi a scartarla se va male, difficilmente a promuoverla. Pochi mesi buoni non dimostrano nulla. Mai capitale reale per il solo risultato di questa osservazione.

## Limiti
- I prezzi sono le aperture di Binance, non eseguiti veri.
- Le monete nuove dal 2026 con un nome che finisce in B sono escluse: sono quasi tutte azioni in forma di token.
- I dati da aprile 2024 a dicembre 2026 servono solo per calcolare i segnali. Il rendimento della strategia in quel periodo non viene calcolato, tranne pochi giorni di dicembre 2026 usati per provare lo script.
