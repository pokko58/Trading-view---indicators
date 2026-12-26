# Esito Sorpresa sugli utili, In-Sample 2005-2019 (26/12/2026)

**Verdetto: REJECT.** Nessuno dei 5 criteri di REGOLE.md è superato. L'Out-of-Sample 2020-2026 non è stato aperto.

| Criterio | Serviva | Risultato | Esito |
|---|---|---|---|
| 1. Extra netto di `D BASE` sull'universo | positivo, t > 3 | -2,5%/anno, t -1,9 (lordo -0,5%, t -0,4) | NO |
| 2. Extra netto positivo nel 2010-14 e nel 2015-19 | entrambi | +0,4% (t 0,3) e -1,5% (t -0,8) | NO |
| 3. Panieri `D` vicini con extra netto positivo | almeno 8 su 10 | 0 su 10 | NO |
| 4. Batte i portafogli a caso, Sharpe sopra SPY | 95%; > 0,48 | 82%; 0,39 | NO |
| 5. Controprova `NEGATIVO` sotto l'universo | sotto | sopra: +2,3%/anno lordo, t 1,4 | NO |

Portafoglio: 10.000 -> 30.840 (7,8%/anno), calo massimo -47,3%. SPY: 35.922 (8,9%/anno), -55,2%. Alpha 0,4%/anno, t 0,12. 634 operazioni, extra medio su SPY +0,14%, t 0,25.
Anche SHOCK e UTILI falliscono: extra netto -3,2% (t -3,2) e -2,2% (t -2,7).

## Le 89 anomalie (rialzi oltre +300% in un giorno, azzerati)
- Il portafoglio usa i prezzi degli ordini, non questo filtro, e fallisce comunque.
- Se fossero prezzi sbagliati poi rientrati, il ritorno resterebbe nei panieri. Anche con tutte e 89 dentro `D BASE` l'effetto sarebbe al massimo 2,5%/anno: l'extra netto salirebbe a circa zero, lontano da t > 3.
- Se fossero rialzi veri concentrati nei titoli del segnale, il risultato migliorerebbe. È poco credibile: su 634 operazioni la migliore ha reso +84,6%.
- Il log non dice quali titoli fossero, quindi questa è una stima, non una verifica caso per caso.

## Limite scoperto dopo
Il test comprendeva anche società estere, che a volte hanno i bilanci in un'altra valuta: questo può falsare le soglie sulla dimensione della sorpresa (panieri `U` e `D 0.2%`). Il paniere principale `D BASE` guarda solo se l'utile è cresciuto e non usa quelle soglie, quindi il verdetto non cambia.
