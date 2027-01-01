# Bollinger Squeeze (Vembit): regole fissate prima di vedere i risultati (01/01/2027)

Solo test, nessun ordine reale. Codice: `scarica_15m.py`, `squeeze.py`.

## Perché dovrebbe funzionare, e perché dubitarne
La volatilità va a ondate: dopo la calma arriva spesso un movimento ampio. Questo è ben documentato, ma riguarda l'AMPIEZZA del movimento, non la DIREZIONE. La strategia scommette sulla direzione della prima rottura, e per questo non c'è una ragione economica forte. A 15 minuti i movimenti sono piccoli e i costi pesano molto.

## Regole
| Passo | Regola |
|---|---|
| Bande | Media a P barre, più e meno K deviazioni standard |
| Squeeze | Larghezza (banda alta - bassa) / media = la minima delle ultime L barre |
| Ingresso | Chiusura sopra la banda alta (long) o sotto la bassa (short) entro W barre da uno squeeze. Ordine all'apertura successiva. Un solo trade per squeeze |
| Uscita | Stop a S% (nella barra, o all'apertura se il prezzo salta), take profit T% se presente, altrimenti chiusura oltre la media (A) o oltre la banda opposta (B). Se stop e target sono nella stessa barra vale lo stop |
| Quantità | 1% del capitale / S, massimo 10 volte il capitale. Ogni mercato è un conto separato |

Vembit non mostra la formula e i valori predefiniti non erano nel testo di Luca. **Configurazione centrale scelta qui, prima dei risultati: P 20, K 2, L 120, W 10, S 1%, T 0, uscita A.** Per non dipendere da questa scelta si prova anche una griglia larga dentro gli intervalli ammessi: P 10/20/50, K 1,5/2/2,5/3, L 50/120/300, W 1/5/10/20, S 0,5/1/2/5, T 0/1/3, uscita A/B = 3.456 combinazioni.

## Dati
Binance a 15 minuti: BTCUSDT ed ETHUSDT dal 2018, EURUSDT dal 2020 (al posto di EUR/USD), PAXGUSDT da settembre 2020 (token d'oro, al posto di XAU/USD). Per euro e oro si tolgono i fine settimana (venerdì 22:00 - domenica 22:00 UTC). Euro e oro sono sostituti, meno liquidi degli originali.

## Costi, andata e ritorno, in % del valore della posizione
| | Ottimistico | Base | Stress |
|---|---|---|---|
| BTC, ETH | 0,04% | 0,06% | 0,14% |
| Oro | 0,01% | 0,02% | 0,05% |
| EUR/USD | 0,003% | 0,01% | 0,03% |

Ottimistico = solo commissione dichiarata da Vembit (0,02% per lato sulle cripto) o spread minimo. Gli spread effettivi non sono pubblicati: base e stress sono ipotesi.

## Come si decide
In-Sample: cripto fino al 31/03/2024, euro e oro fino al 31/12/2024. Out-of-Sample: il resto, fino a novembre 2026, aperto una volta sola e solo se In-Sample, a costi base, la configurazione centrale supera tutti i criteri:
1. guadagno medio per trade positivo sui 4 mercati insieme, t > 2 (raggruppando per settimana);
2. positivo in almeno 3 mercati su 4;
3. meglio del 95% di 200 versioni con gli stessi ingressi e direzione a caso;
4. positivo in entrambe le metà del periodo;
5. almeno l'80% delle combinazioni vicine (un parametro alla volta) positive;
6. CAGR almeno 10% e calo massimo entro il 35%, media dei 4 conti.

In più, a scopo descrittivo e solo In-Sample: walk-forward (ogni anno la migliore combinazione dei 2 anni prima) e quante volte un test di 7/30/90 giorni come quello di Vembit mostra un guadagno.
