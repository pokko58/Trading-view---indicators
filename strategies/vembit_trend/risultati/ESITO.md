# Esito: NEEDS MORE TESTING (01/01/2027). Solo soldi finti

In-Sample (2018 - marzo 2024): 7 criteri su 7. Out-of-Sample (aprile 2024 - novembre 2026), aperto una volta: **fallito**, 3 criteri su 4.

| Costi base, rischio 1% | In-Sample | Out-of-Sample |
|---|---|---|
| Trade | 69 | 36 |
| Win rate | 51% | 33% |
| Medio netto per trade (sul valore della posizione) | +13,1% (t 2,45) | +0,6% (t 0,28) |
| Senza i 5 trade migliori | +5,0% | -3,5% |
| CAGR | 14,0% | 0,7% |
| Calo massimo | -12% | -10% |
| Sharpe | 1,18 | 0,15 |
| Metà BTC e metà ETH tenuti fermi: CAGR / calo | 29,7% / -88% | -15,1% / -59% |
| Con costi stress: CAGR | 13,0% | -0,1% |

Criteri Out-of-Sample: medio per trade positivo sì; Sharpe sopra il tenere fermo sì; CAGR almeno 10% a rischio 2% **NO (1,1%)**; meglio dell'80% dei periodi a caso sì (89%).

## Lettura
- Ha protetto dal calo delle cripto, ma non ha guadagnato: 10.000 sono diventati 10.189 in 2 anni e 8 mesi.
- Il guadagno storico viene quasi tutto dal 2019-2021 e da pochi trade molto grandi.
- 36 trade sono pochi: non si può dire né che il vantaggio sia sparito né che ci sia ancora.
- In-Sample `trend.py` (conto approssimato) dà CAGR 14,4% e calo -16%; `verifica.py` (conto esatto, qui sopra) 14,0% e -12%. Trade identici.
- Il periodo 2024-2026 ora è stato visto: ogni modifica fatta dopo va provata su dati nuovi. Vale anche per la strategia parente in `cripto_trend/`.
- Il costo di mantenimento di Vembit non è noto. Prezzi Binance, non Vembit. Tasse escluse.
