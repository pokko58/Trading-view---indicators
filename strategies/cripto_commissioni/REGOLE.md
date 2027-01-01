# Incasso della commissione dei perpetui: regole fissate prima dei risultati (01/01/2027)

Solo test, nessun ordine reale. **Idea:** chi specula a leva con i future perpetui paga una commissione (funding) ogni poche ore a chi sta dall'altra parte. Si compra la moneta e si vende lo stesso importo di perpetuo: il prezzo si annulla e resta la commissione.
**Perché dovrebbe funzionare:** chi vuole leva al rialzo è disposto a pagarla. **Perché dubitarne:** è un'idea nota, i grandi operatori la comprimono, e si rischia il fallimento della borsa.

| Passo | Regola |
|---|---|
| Dati | Binance: perpetui USDT e relativa moneta a pronti, anche quelli tolti dal listino |
| Universo | Ogni giorno, i 10 perpetui più scambiati (media 30 giorni) che hanno anche la moneta a pronti, esclusi indici e monete stabili, con almeno 30 giorni di storia |
| Ingresso | Commissione media degli ultimi 7 giorni sopra il 10% annuo |
| Uscita | Commissione media sotto il 3% annuo, o moneta fuori dai primi 15 |
| Quantità | 70% del capitale in monete, 30% a garanzia, diviso in parti uguali (minimo 5 parti). Nessuna moneta adatta = fermi, al tasso USA |
| Quando | Decisione alla chiusura giornaliera, esecuzione alla chiusura del giorno dopo |
| Costi per lato e per gamba | 0,05% ottimistico, **0,10% base**, 0,20% stress |

In-Sample febbraio 2020 - ottobre 2024 (circa 70%), Out-of-Sample novembre 2024 - novembre 2026: non scaricato. Si apre, una volta, solo se passa tutto:
1. rendimento oltre il tasso USA con t > 2,5;
2. CAGR almeno 10% e sopra SPY con dividendi, Sharpe sopra SPY;
3. calo massimo entro il 15%;
4. oltre il tasso USA sia nel 2020-2021 sia nel 2022-ottobre 2024;
5. almeno 8 varianti su 10 sopra il tasso USA e con Sharpe sopra SPY: ingresso 5%, 15%, 20%; media a 3, 14, 30 giorni; 5 monete; 20 monete; solo BTC ed ETH; esecuzione un giorno dopo;
6. meglio del 95% delle versioni con segnali spostati nel tempo;
7. oltre il tasso USA anche con costi stress e senza la moneta migliore.

Out-of-Sample: stessi punti 2 e 3 e rendimento oltre il tasso USA. Mai capitale reale.
Limiti: una sola borsa, USDT = dollaro, niente fallimenti della borsa, garanzia ricostituita ogni giorno, tasse escluse.
