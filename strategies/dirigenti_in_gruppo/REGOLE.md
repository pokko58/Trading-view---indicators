# Dirigenti che comprano in gruppo: regole e criteri

Fissati il 30/12/2026, prima di qualsiasi risultato reale. Solo soldi finti.

**Versione 2 (30-31/12/2026).** I dati previsti all'inizio (Quiver su QuantConnect) richiedono una licenza a pagamento. Ora si usano quelli ufficiali e gratuiti della SEC, dal 2006. Nessun rendimento era stato visto, quindi periodi e soglie sono stati fissati di nuovo: con più anni si torna a t > 3, come nelle due prove precedenti.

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
| Acquisto valido | Modulo Form 4, codice ufficiale P (acquisto sul mercato), fatto da dirigente o consigliere persona fisica, comunicato entro 10 giorni. Il prezzo dichiarato deve stare entro il 10% dalla chiusura di quel giorno o del precedente |
| Segnale | Almeno 2 persone diverse, almeno 10.000 $ ciascuna, negli ultimi 21 giorni di borsa. Se il prezzo è identico per tutti è scartato (piano aziendale o collocamento) |
| Data usata | Quella di deposito alla SEC, quando il pubblico può leggerlo. Mai quella dell'acquisto |
| Decisione | Una volta a settimana sui dati di venerdì, ordine all'apertura di martedì |
| Portafoglio | 10.000 $, 20 posizioni da circa il 5%, precedenza a chi ha speso di più rispetto al valore della società, nessuna leva |
| Uscita | Dopo 126 giorni di borsa (6 mesi), oppure dopo una chiusura il 30% sotto l'ingresso |
| Costi | 0,10 / 0,25 / 0,50% per lato secondo gli scambi, più commissioni IBKR. OTTIMISTICO dimezza, STRESS raddoppia lo slippage |

## Periodi
- PROVA (2012): solo qualità dei dati. Non compra e non mostra rendimenti.
- IN_SAMPLE: luglio 2006 - 2019 (13 anni e mezzo, circa due terzi).
- OUT_OF_SAMPLE: 2020 - settembre 2026 (circa un terzo), aperto una volta sola.

## Controllo dei dati (PROVA): quando ci si ferma
1. Se gli acquisti riconosciuti sono meno di 1.000 nel test, il collegamento tra nomi SEC e titoli non funziona e va corretto.
2. Se "prezzo diverso" supera il 20% delle righe collegate, si controlla l'abbinamento prima di guardare i rendimenti.
3. La copertura delle società poi sparite deve essere simile a quella delle altre (definizione corretta dopo la PROVA, vedi sotto).
4. La riga NOMI controlla che i titoli rinominati abbiano il nome dell'epoca (PCLN, COH, UTX), altrimenti si perderebbero proprio quelli.

### Esito della PROVA 2012 (31/12/2026): dati utilizzabili
- 15.515 acquisti riconosciuti, prezzo diverso nel 4% circa dei casi, nomi dell'epoca corretti.
- Il controllo 3 sembrava fallito: con acquisti il 5% delle società sparite nel 2012 contro il 41% delle altre (28% contro 49% nel 2011). Verifica sui dati SEC, senza QuantConnect, su 50 società uscite dalla borsa nel 2012 (elenco fatto a memoria, non completo): solo 4 hanno acquisti nel 2012 e 21 nel 2011. Quindi mancano gli acquisti, non il collegamento: chi sta per essere comprato tratta in segreto e i suoi dirigenti di norma non possono comprare, e nell'anno di uscita ci sono meno mesi.
- Il controllo ora considera "sparite" solo le società rimaste in borsa almeno per tutto l'anno successivo. **Soglia fissata prima dell'IN_SAMPLE:** nella media 2007-2017 la loro copertura deve essere almeno tre quarti di quella delle altre. Se non lo è, il risultato non vale finché non si trova la causa.
- Le regole di acquisto e i criteri di promozione non sono cambiati. La PROVA non mostra rendimenti.

## Criteri di promozione IN_SAMPLE (servono tutti, costi BASE)
1. Paniere D BASE meglio dell'universo al netto dei costi con **t > 3**.
2. Differenza D BASE - GEMELLI (titoli con scambi e calo simili, senza acquisti) con **t > 2**.
3. Extra netto positivo sia nel 2006-2012 sia nel 2013-2019.
4. Almeno 7 varianti vicine su 8 con extra netto positivo: uno, tre, 10g, 42g, dura63, dura252, liquide, tardi.
5. D tardi (una settimana di attesa in più) conserva almeno metà dell'extra netto: se sparisce, il guadagno è di chi arriva prima di noi oppure è un errore di date.
6. Il portafoglio batte il 95% dei 200 portafogli casuali.

Solo se passano tutti si apre una volta l'OUT_OF_SAMPLE, che deve dare **t > 1,65** per D BASE netto e differenza positiva sui GEMELLI. Per il paper trading, sull'intero 2006-2026 il portafoglio deve anche superare l'S&P 500 con dividendi per rendimento e Sharpe, rendere almeno il 10% l'anno e restare in utile sull'universo con costi STRESS.

## Limiti noti
- I dati SEC sono quelli scritti dai dirigenti nei moduli: possono contenere errori. Circa il 2% ha un simbolo mancante ed è perso.
- I titoli si collegano per nome: chi ha sbagliato a scriverlo si perde, ma il controllo sul prezzo evita abbinamenti sbagliati.
- La SEC non distingue qui gli acquisti programmati in anticipo da quelli decisi al momento.
- Tasse e cambio euro/dollaro non inclusi.

## Collaudo fatto (dati finti, vero motore LEAN)
- 289 ordini controllati: 284 al prezzo di apertura più lo slippage previsto, 5 chiusure di titoli tolti dalla borsa.
- 154 ingressi su 154 ricontrollati a parte: sempre almeno 2 persone e modulo già pubblico.
- Vantaggio inserito apposta: trovato (t 9). Nessun vantaggio: t netto tra -0,4 e 1,4 in quattro prove.
- Rialzo inserito solo nei due giorni dopo il primo acquisto, prima che sia usabile: non catturato (t 0,2).
- Il motore scarica davvero i dati SEC dal nostro archivio GitHub, e i file sono identici all'originale.
