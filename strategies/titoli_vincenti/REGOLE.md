# Cosa avevano in comune i titoli vincenti: regole fissate prima dei risultati (31/12/2026)

File: `vincenti_quantconnect.py` (QuantConnect, piano gratuito). È uno studio: non compra niente.

## Domanda
Quali caratteristiche, **note prima della salita**, distinguono le azioni che hanno reso almeno il 20% l'anno per 5 anni (10.000 che diventano 24.883) da tutte le altre?

## Come funziona
- Una fotografia l'anno a fine aprile, dal 2000 al 2014, di tutte le azioni di società USA con almeno un anno di storia, prezzo >= 5 $ e scambi medi >= 1 mln $/giorno. Sono comprese quelle poi fallite, acquisite o delistate.
- Cinque anni dopo si guarda il rendimento, dividendi compresi. Chi esce dalla Borsa resta fermo all'ultimo prezzo.
- 17 tratti, più tre gruppi: tutti i tratti insieme, tecnologia, i filtri iniziali di Luca. Per ogni tratto si prende il 20% dei titoli con il valore più alto.
- Le righe `(DOPO)` usano la crescita futura: servono a capire, non a scegliere.

## Quando un tratto "regge"
Tutte queste condizioni insieme:
1. gruppo A (fotografie 2000-2004): probabilità di trovare un vincente almeno 1,25 volte quella generale, e rendimento medio superiore;
2. lo stesso nel gruppo B (2009-2014), che non ha anni in comune con A;
3. probabilità superiore a quella generale in almeno tre fotografie su quattro;
4. aumento superiore a quello che un tratto inventato raggiunge solo 3 volte su 1000 (500 tratti a caso).

`SCELTI IN A`: i tratti buoni nel solo gruppo A, uniti a pesi uguali e giudicati su B.

## Divisione per settore (aggiunta il 01/01/2027, prima di qualsiasi risultato)
I criteri si cercano su tutto il mercato. Poi le società che li rispettano sono divise negli 11 settori Morningstar: quante sono, quante sono diventate vincenti e, per confronto, la quota di vincenti di tutto il settore. Due tabelle:
- `SCELTI IN A, visti in B`: criteri scelti sul 2000-2004, società del 2009-2014. È la più onesta.
- `CRITERI TROVATI, tutti gli anni`: solo i criteri che reggono. Se nessuno regge, non c'è niente da dividere.

"Rispettare i criteri" vuol dire stare nel 20% migliore dell'anno con la media, a pesi uguali, dei criteri. I numeri sommano le fotografie, quindi la stessa società può contare in più anni. La tabella descrive: scegliere dopo i settori migliori sarebbe una nuova ipotesi da verificare.

## Cosa NON dimostra
- Un tratto che regge è un'ipotesi, non una strategia: mancano costi, portafoglio e uscite. Va scritta una strategia e giudicata una volta sola sul 2020-2026, mai guardato finora.
- Le finestre di 5 anni si sovrappongono: 15 fotografie valgono circa 3-4 periodi indipendenti.
- Gli anni 2004-2019 non sono del tutto puliti: alcuni tratti sono già stati visti nei test precedenti.
- I tratti a caso non si muovono in gruppo come i titoli veri (per esempio tutti i piccoli insieme): il confronto è quindi un po' generoso.
- La copertura dei bilanci prima del 2004 è da verificare: la riga `F` di ogni anno la mostra.
- Nazione e settore potrebbero essere quelli attribuiti oggi. Un crollo dell'ultimo giorno prima del delisting può sfuggire.

## Prova sui dati veri (01/01/2027, solo copertura, nessun rendimento guardato)
- 1.630 titoli nel 2009 e 1.894 nel 2010. Tratti disponibili per l'86-100% dei titoli.
- Trovato un errore: la spesa in ricerca arriva con il segno meno, quindi `RICERCA` avrebbe premiato chi NON fa ricerca. Corretto prima dello studio.
- `CRESC 3a` vuota e `FILTRI LUCA` a zero: la prova partiva dal 2008 e non aveva il bilancio di tre anni prima. Nello studio la crescita a 3 anni esiste dalla fotografia 2002.
- L'8-10% dei titoli non ha un settore. Se sono soprattutto società poi sparite, le percentuali di vincenti dei settori risultano troppo alte: va letta anche la riga `SENZA SETTORE`.
- Vendite, utili e flussi sembrano quelli dell'ultimo bilancio annuale (verificato su Apple), quindi possono avere fino a circa un anno.

## Controlli sul codice (dati finti)
- Motore LEAN 2.5.18356: fotografia 2009 con 227 titoli, 30,4% di vincenti, media x2,03; il calcolo separato dà 227, 30,4%, x2,04.
- Il legame inserito apposta viene trovato. In 4 serie casuali di soli dati a caso nessun tratto supera l'esame.
- La divisione per settore coincide con un ricalcolo separato in 5 serie su 5 (per esempio 521 società scelte, 178 vincenti).
- Questi numeri provano il codice, non dicono nulla sul mercato.
