# Dirigenti che comprano in gruppo: regole e criteri

Fissati il 30/12/2026, prima di qualsiasi risultato reale. Solo soldi finti.

## Idea e ragione economica
Comprare azioni USA quando almeno due persone tra dirigenti e consiglieri comprano, con soldi loro e nello stesso mese, azioni della propria società. Chi dirige può vendere per tanti motivi (casa, tasse, diversificare), ma compra quasi solo se pensa che il prezzo salirà. Se lo fanno in più persone è meno probabile che sia un caso.

## Perché potrebbe NON funzionare
- Gli acquisti sono pubblici: molti fondi li leggono in pochi minuti. Uno studio del 2026 (Ozlen e Batumoglu, letto solo tramite un articolo di Alpha Architect) attribuisce il 70-80% del guadagno al periodo prima della pubblicazione.
- L'effetto trovato negli studi (Alldredge e Blank 2019: oltre 2% nel mese successivo) è concentrato nel primo mese e in genere nelle società piccole, dove i costi sono alti.
- I dirigenti spesso comprano dopo un calo: il guadagno può essere un semplice rimbalzo. Per questo c'è il confronto con i "gemelli".
- È circa la tredicesima idea provata: una può sembrare buona per caso.

## Regole
| Voce | Regola |
|---|---|
| Titoli | Azioni USA, prezzo almeno 5 $, scambi medi almeno 1 milione $ al giorno, almeno 252 giorni di storia. Società non USA escluse |
| Acquisto valido | Azioni ricevute, prezzo pagato entro il 5% da una delle ultime 6 chiusure (esclude premi e opzioni), compratore persona fisica (esclusi fondi, trust, società) |
| Segnale | Almeno 2 persone diverse, almeno 10.000 $ ciascuna, negli ultimi 21 giorni di borsa. Se il prezzo è identico per tutti è scartato (piano aziendale o collocamento) |
| Ritardo | Un acquisto si usa solo dopo 3 giorni di borsa: la legge ne concede 2 per comunicarlo |
| Decisione | Una volta a settimana sui dati di venerdì, ordine all'apertura di martedì |
| Portafoglio | 10.000 $, 20 posizioni da circa il 5%, precedenza a chi ha speso di più rispetto al valore della società, nessuna leva |
| Uscita | Dopo 126 giorni di borsa (6 mesi), oppure dopo una chiusura il 30% sotto l'ingresso |
| Costi | 0,10 / 0,25 / 0,50% per lato secondo gli scambi, più commissioni IBKR. OTTIMISTICO dimezza, STRESS raddoppia lo slippage |

## Periodi
I dati di QuantConnect iniziano ad aprile 2014: meno dei 10-15 anni voluti, è un limite.
- PROVA (2014-06/2022): solo qualità dei dati. Non compra e non mostra rendimenti, quindi non consuma nessun periodo.
- IN_SAMPLE: luglio 2014 - 2021 (7 anni e mezzo).
- OUT_OF_SAMPLE: 2022 - novembre 2026 (circa 40%), aperto una volta sola.

## Controllo dei dati (PROVA): quando ci si ferma
1. Le righe "neg" (vendite) devono esserci in ogni anno. Se prima del 2021 non si distinguono acquisti e vendite, il test non si fa.
2. Dopo maggio 2021 i dati dicono il tipo di operazione. Nel 2022, `P vicino` diviso gli acquisti riconosciuti dal prezzo (`compra` per `vicino`) dice quanti sono acquisti veri; `P vicino` diviso `P` dice quanti ne perdiamo. La soglia del 5% si può cambiare solo per questo motivo e solo prima di vedere rendimenti.
3. Le righe G dicono se la data è quella dell'operazione o della comunicazione. Se è quella dell'operazione e più del 5% delle comunicazioni arriva con oltre 4 giorni di ritardo, il paniere principale diventa "D tardi" (8 giorni di attesa).
4. La copertura delle società poi sparite deve essere simile a quella delle altre: altrimenti c'è survivorship bias e il risultato vale meno.

## Criteri di promozione IN_SAMPLE (servono tutti, costi BASE)
1. Paniere D BASE meglio dell'universo al netto dei costi con **t > 2**.
2. Differenza D BASE - GEMELLI (titoli con scambi e calo simili, senza acquisti) con **t > 2**.
3. Extra netto positivo sia nel 2014-2017 sia nel 2018-2021.
4. Almeno 7 varianti vicine su 8 con extra netto positivo: uno, tre, 10g, 42g, dura63, dura252, liquide, tardi.
5. D tardi (una settimana di attesa in più) conserva almeno metà dell'extra netto: se sparisce, il guadagno è di chi arriva prima di noi oppure è un errore di date.
6. Il portafoglio batte il 95% dei 200 portafogli casuali.

Solo se passano tutti si apre una volta l'OUT_OF_SAMPLE, che deve dare **t > 1,65** per D BASE netto e differenza positiva sui GEMELLI. Per il paper trading, sull'intero 2014-2026 il portafoglio deve anche superare l'S&P 500 con dividendi per rendimento e Sharpe, rendere almeno il 10% l'anno e restare in utile sull'universo con costi STRESS.

### Perché t > 2 e non t > 3 come nelle due prove precedenti
La soglia cambia perché sono pochi anni: con 7 anni e mezzo un t di 3 sarebbe quasi irraggiungibile anche per un effetto vero. In cambio la conferma sul secondo periodo ha una soglia propria. Per una strategia senza valore, la probabilità di superare t > 2 e poi t > 1,65 è circa 0,11%, simile a quella del solo t > 3 (0,13%). Rispetto a prima, quando dopo il t > 3 era prevista comunque la prova sul secondo periodo, il primo cancello è più facile: lo dichiaro. Le due strategie precedenti sarebbero state bocciate anche così (t -1,9 e 0,6).

## Limiti noti
- Pochi anni e quasi tutti di mercato in rialzo; l'effetto deve essere forte per vedersi.
- Prima di maggio 2021 gli acquisti sono riconosciuti dal prezzo, non dal codice ufficiale.
- Le vendite (paniere VENDITE) prima del 2021 possono includere azioni trattenute per le tasse: servono solo da informazione.
- Tasse e cambio euro/dollaro non inclusi.

## Collaudo fatto (dati finti, vero motore LEAN)
- 292 ordini su 292 eseguiti al prezzo di apertura più lo slippage previsto, più 4 chiusure per titoli tolti dalla borsa.
- 75 ingressi su 75 ricontrollati a parte: sempre almeno 2 persone e comunicazione già pubblica.
- Vantaggio inserito apposta: trovato (t 9). Nessun vantaggio: t netto tra -0,3 e 1,7 in quattro prove.
- Rialzo inserito solo nei due giorni dopo il primo acquisto, prima che sia usabile: non catturato (t 0,0).
- Il controllo delle date distingue correttamente data dell'operazione e data della comunicazione.
