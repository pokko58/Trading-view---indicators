# Trend sulle criptovalute: regole fissate prima di vedere i risultati (01/01/2027)

Codice: `cripto_trend.py`, dati: `backtest/cripto/scarica.py`. Solo test, nessun ordine reale.

## Perché dovrebbe funzionare
Le cripto non hanno utili o bilanci a cui ancorare il prezzo. Chi compra spesso segue chi ha già guadagnato, e chi è a leva viene liquidato quando scende: i movimenti tendono a durare. Chi segue il trend prova a salire sul movimento e a stare fuori dai crolli. Lo studio "Catching Crypto Trends" (2025) usa la stessa famiglia di regole sulle 20 monete più scambiate e dichiara uno Sharpe sopra 1,5 al netto dei costi.

**Motivi per dubitarne:** di quello studio ho letto solo il riassunto. Un altro lavoro ("The Cryptocurrency Trend Factor Revisited", 2026) ha ricontrollato un fattore trend famoso e, corretti gli errori, lo Sharpe è passato da 2,08 a 0,01; esclusa una sola moneta torna a 1,21, ma con commissioni alte non si distingue più da zero. I cicli completi delle cripto sono pochi, circa due nei nostri dati.

## Regole
| Passo | Regola |
|---|---|
| Dati | Tutte le coppie USDT a pronti di Binance, anche quelle tolte dal listino. Escluse monete stabili, valute, oro, azioni in forma di token, token a leva e copie di altre monete |
| Universo | Ogni settimana, le 20 più scambiate (mediana degli ultimi 30 giorni, almeno 1 mln $/giorno) con almeno 100 giorni di storia e volatilità sopra il 20% annuo |
| Segnale | Per 20, 50 e 100 giorni: si entra quando la chiusura è la più alta del periodo, si esce quando scende sotto il punto medio tra massimo e minimo del periodo, che può solo salire. Il segnale è la media dei tre: 0, 1/3, 2/3 o 1 |
| Quantità | Segnale x (40% / volatilità annua a 60 giorni) / numero di monete nell'universo. Massimo 20% per moneta, 100% in totale, niente leva, solo acquisti |
| Quando | Decisione alla chiusura di domenica (UTC), ordini all'apertura di lunedì. Variazioni sotto lo 0,5% del capitale ignorate |
| Uscita | Quando il segnale va a zero o la moneta esce dall'universo. Nessun target |
| Liquidità | Rende 0% (ipotesi severa) |
| Costi per lato | 0,10% ottimistico, **0,30% base**, 0,60% stress |
| Monete tolte dal listino | Vendute all'ultimo prezzo meno il 10% |

I parametri sono scelti prima e non ottimizzati, quindi il walk-forward si riduce a leggere i risultati anno per anno.

## Come si decide
In-Sample gennaio 2018 - marzo 2024 (70%), Out-of-Sample aprile 2024 - novembre 2026 (30%). È circa la quindicesima idea provata.

L'extra è l'alfa settimanale della strategia rispetto a (a) lo stesso paniere di monete tenuto sempre e (b) Bitcoin, con errori Newey-West. Si apre l'Out-of-Sample solo se, In-Sample e con costi base:
1. alfa positivo con t > 2;
2. CAGR almeno 10% e superiore a SPY con dividendi; Sharpe superiore a SPY, a Bitcoin e al paniere;
3. calo massimo entro il 35%;
4. alfa positivo sia nel 2018-2020 sia nel 2021-marzo 2024;
5. almeno 8 delle 10 varianti vicine con alfa positivo e Sharpe superiore a SPY: finestre corte (10/30/60), finestre lunghe (40/90/180), 10 monete, 30 monete, decisione ogni giorno, decisione ogni 4 settimane, ordini con un giorno di ritardo, momentum semplice a 12 settimane, quantità uguali, solo BTC ed ETH;
6. Sharpe superiore al 95% delle versioni con gli stessi periodi dentro/fuori spostati a caso nel tempo;
7. alfa positivo anche con costi stress e anche togliendo la moneta che ha guadagnato di più.

**Out-of-Sample, una volta sola:** alfa positivo; CAGR almeno 10% e superiore a SPY; Sharpe superiore a SPY; calo massimo entro il 35%; meglio dell'80% delle versioni spostate nel tempo. Se fallisce: REJECT. Se passa: PAPER TRADE solo se l'alfa su tutto il periodo ha t > 3, altrimenti NEEDS MORE TESTING. Mai capitale reale.

## Quanto è pulito il periodo di prova
Si conosce già la storia di Bitcoin fino al 2026, e a dicembre è stato provato Bitcoin con media a 200 giorni. Quindi nemmeno l'Out-of-Sample è del tutto vergine.

## Limiti noti
- Una sola borsa: le monete mai quotate su Binance mancano. A inizio 2018 le monete con dati sufficienti sono pochissime.
- USDT è trattato come un dollaro. Mancano tasse, cambio EUR/USD e rischio di fallimento della borsa.
- Interactive Brokers offre in Europa molte meno monete di Binance: se la strategia passasse, andrebbe verificato cosa si può davvero comprare.
