# Strategia fondamentale senza stop loss: regole fissate prima dei risultati (01/01/2027)

Idea di Luca: "riprovare la strategia sui fondamentali senza stop loss, magari vendendo solo se il titolo è in perdita più del 20% per 2 anni".

## Regole
- **Acquisti:** come la versione A (sei filtri, sconto di almeno il 25% sul fair value, niente banche e immobiliari).
- **Vendite:** nessuno stop, nessun target, nessun limite di 12 mesi, nessuna vendita se i dati peggiorano.
  - DI_FILA (scelta principale): il primo giorno di borsa di ogni mese si guarda il prezzo. Si vende se è oltre il 20% sotto l'acquisto a tutti i controlli per 24 mesi di fila. Un solo controllo sopra la soglia azzera il conteggio.
  - CONTROLLO (lettura alternativa): un solo controllo 24 mesi dopo l'acquisto.
- **Portafoglio:** 20 titoli, 5% ciascuno, massimo 8 per settore. Prima erano al massimo 10 titoli, anche loro di circa il 5%: senza vendite metà del capitale sarebbe rimasta ferma.
- Un titolo venduto si può ricomprare dopo 3 mesi. Prezzi con dividendi inclusi. Costi come nella versione A.

## Il problema dei primi acquisti
Chi guadagna non si vende mai, quindi i 20 posti si riempiono presto e si compra quasi più nulla. Il risultato di un solo portafoglio può essere fortuna. Per questo lo stesso test calcola anche:
- **R**: tutti i titoli segnalati, senza limite di posti, con quattro regole di vendita (DI_FILA, CONTROLLO, MAI, 12 MESI);
- **C**: 300 portafogli da 20 titoli che scelgono a caso tra i segnali;
- **I**: lo stesso portafoglio iniziato in 13 anni diversi.

Le simulazioni usano prezzi mensili e un costo di 0,20% per lato.

## Promossa solo se tutte vere (DI_FILA)
1. Tutti i titoli segnalati meglio dell'universo, dopo i costi, con t > 3. La soglia è più alta di prima perché questi anni sono già stati usati per molti test.
2. Vantaggio positivo in entrambe le metà del periodo.
3. Strategia almeno al 10% l'anno e sopra SPY sia nel rendimento sia nello Sharpe.
4. Almeno l'80% dei 300 portafogli casuali batte SPY, e almeno 10 partenze su 13.

CONTROLLO è solo un confronto: se va meglio, non diventa la nuova scelta. Se MAI fa come DI_FILA, la regola dei 2 anni non serve.
Il 2004-2019 è già stato visto: un buon risultato è un indizio, non una prova. Se promossa, si apre il 2020-2026 una volta sola. Il file non lo contiene.

## Controlli sul codice
Sul motore LEAN con dati finti: vendite confrontate con un ricalcolo indipendente in 4 prove, nessun errore. Senza vantaggio nei dati non ne segnala (t -0,8); con un vantaggio inserito apposta lo trova (t 4,7).
