# region imports
from AlgorithmImports import *
import math
import numpy as np
from statistics import NormalDist
# endregion

# =====================================================================
#  AZIONI MENO SCAMBIATE v1 (azioni USA, solo studio: NON compra niente)
#  Regole e criteri fissati il 02/01/2027, prima di qualsiasi risultato.
#  Non c'e' nessuna riga da cambiare: incolla e premi Backtest.
#  Il grafico resta piatto a 10.000: e' normale, i risultati sono nel log.
# =====================================================================
INIZIO, FINE = (2001, 1, 2), (2018, 12, 31)     # il 2019-2026 resta chiuso

PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
GRANDI = 500               # le societa' di maggior valore in quel momento
POSIZIONI = 30             # portafoglio realistico da 10.000
COMPRA, TIENI = 0.20, 0.40 # si compra nel 20% migliore, si vende fuori dal 40% migliore
MAX_SETTORE = 7
MAX_PESO = 0.10
SALTO = (-0.75, 3.0)       # movimenti di un giorno oltre questi limiti vanno confermati
PERDITA_SPARITO = 0.30     # in piu', per chi era gia' in difficolta'
N_CASO = 200
N_PROVE = 52               # idee gia' provate nel progetto, per il Deflated Sharpe
MAX_TITOLI = 15000
ANNO = 252                 # giorni di borsa
CORTA, LUNGA = 21, 63      # giorni della misura
VERSIONI = ["GRANDI", "TUTTE"]
VARIANTI = ("20%", "10%", "30%", "trimestre", "63 giorni", "stress", "coda", "neutro")


def slippage(scambi):
    """Costo per lato: i titoli poco scambiati costano di piu'."""
    return 0.001 if scambi > 20e6 else 0.0025 if scambi > 5e6 else 0.005 if scambi > 2e6 else 0.01


def numero(x):
    try:
        x = float(x)
        return x if math.isfinite(x) else math.nan
    except Exception:
        return math.nan


def media_t(v, q=3):
    """Media e t di Newey-West: tiene conto dei mesi che si somigliano."""
    n = len(v)
    if n < 12:
        return 0.0, 0.0
    m = float(np.mean(v))
    e = v - m
    s = float(e @ e) + 2 * sum((1 - k / (q + 1)) * float(e[k:] @ e[:-k]) for k in range(1, q + 1))
    return m, (m * n / math.sqrt(s) if s > 0 else 0.0)


def deflated(v):
    """Probabilita' che l'extra sia vero dopo N_PROVE tentativi (Bailey e Lopez de Prado)."""
    n, z = len(v), (v - v.mean()) / max(v.std(), 1e-12)
    sr, g3, g4 = v.mean() / max(v.std(ddof=1), 1e-12), float((z ** 3).mean()), float((z ** 4).mean())
    N, g = NormalDist(), 0.5772156649
    soglia = ((1 - g) * N.inv_cdf(1 - 1 / N_PROVE) + g * N.inv_cdf(1 - 1 / (N_PROVE * math.e))) / math.sqrt(n)
    return N.cdf((sr - soglia) * math.sqrt(n - 1) / math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr * sr, 1e-9)))


class Stato:
    __slots__ = ("i", "ultimo", "n", "scambi", "sospetto", "prezzo", "visto", "chiuso")

    def __init__(self, i):
        self.i = i
        self.ultimo = None      # ultimo prezzo, comprensivo di dividendi e frazionamenti
        self.n = 0
        self.scambi = 0.0
        self.sospetto = False
        self.prezzo = 0.0
        self.visto = 0          # ultimo giorno con un prezzo
        self.chiuso = False     # sparito dal listino


class Paniere:
    """Portafoglio simulato con i rendimenti giornalieri, dividendi compresi."""

    def __init__(self, costi=1.0, commissione=0.0):
        self.t, self.v = np.zeros(0, int), np.zeros(0)
        self.cassa = 10000.0
        self.costi, self.commissione = costi, commissione
        self.mesi, self.inizio_mese, self.giri = [], 10000.0, 0.0
        self.utili = None       # guadagno per titolo, solo dove serve

    def valore(self):
        return self.cassa + float(self.v.sum())

    def passo(self, R):
        if self.utili is not None:
            np.add.at(self.utili, self.t, self.v * R[self.t])
        self.v = self.v * (1 + R[self.t])

    def equipesa(self, titoli, costo):
        """Tutti i titoli indicati, in parti uguali: si paga solo cio' che cambia."""
        tot = self.valore()
        quota = tot / max(len(titoli), 1)
        prima, dopo = np.zeros(MAX_TITOLI), np.zeros(MAX_TITOLI)
        prima[self.t] = self.v
        dopo[titoli] = quota
        d = np.abs(dopo - prima)
        self.giri += float(d.sum()) / 2 / tot
        resta = tot - float((d * costo).sum()) * self.costi
        self.t = titoli.copy()
        self.v = np.full(len(titoli), resta / max(len(titoli), 1))
        self.cassa = 0.0 if len(titoli) else resta

    def rivedi(self, idx, voti, sett, costo):
        """30 titoli, massimo 7 per settore. 'voti' alto = migliore; nan = dato mancante."""
        ok = np.isfinite(voti)
        idx, voti, sett = idx[ok], voti[ok], sett[ok]
        n = len(idx)
        if n < 50:
            return
        ordine = np.argsort(-voti, kind="stable")
        rango = np.full(MAX_TITOLI, n)
        rango[idx[ordine]] = np.arange(n)
        fuori = rango[self.t] >= TIENI * n
        tot = self.valore()
        if fuori.any():
            self.giri += float(self.v[fuori].sum()) / tot
            self.cassa += float((self.v[fuori] * (1 - costo[self.t[fuori]])).sum())
            self.cassa -= self.commissione * int(fuori.sum())
            self.t, self.v = self.t[~fuori], self.v[~fuori]
        tot = self.valore()
        for k in np.flatnonzero(self.v > MAX_PESO * tot):
            d = self.v[k] - MAX_PESO * tot
            self.cassa += d * (1 - costo[self.t[k]]) - self.commissione
            self.giri += d / tot
            self.v[k] -= d
        gia, conta = set(self.t.tolist()), {}
        for i in gia:
            c = sett[ordine[rango[i]]]
            conta[c] = conta.get(c, 0) + 1
        nt, nv = [], []
        for j in ordine[:int(COMPRA * n)]:
            if len(gia) + len(nt) >= POSIZIONI:
                break
            i, c = int(idx[j]), sett[j]
            if i in gia or conta.get(c, 0) >= MAX_SETTORE:
                continue
            importo = min(tot / POSIZIONI, self.cassa)
            if importo < 0.01 * tot:
                break
            conta[c] = conta.get(c, 0) + 1
            self.cassa -= importo
            nt.append(i)
            nv.append((importo - self.commissione) / (1 + costo[i]))
        self.t = np.append(self.t, np.array(nt, int))
        self.v = np.append(self.v, nv)

    def fine_mese(self):
        v = self.valore()
        self.mesi.append(v / self.inizio_mese - 1)
        self.inizio_mese = v


class MenoScambiate(QCAlgorithm):

    def initialize(self):
        self.set_start_date(*INIZIO)
        self.set_end_date(*FINE)
        self.set_cash(10000)
        self.spy = self.add_equity("SPY", Resolution.DAILY).symbol
        self.stati, self.esclusi = {}, set()
        self.R, self.costo = np.zeros(MAX_TITOLI), np.zeros(MAX_TITOLI)
        self.L = np.zeros((ANNO, MAX_TITOLI), dtype=np.float32)     # ultimo anno di rendimenti
        self.giorno = 0
        self.mese = self.mese_visto = None
        self.attesa = None
        self.avviato = False
        self.spy_mesi, self.tassi, self.date_mesi = {}, {}, []
        self.anomalie = self.confermati = self.usati = self.spariti = self.puniti = 0
        self.errori, self.conteggi, self.scambi_gruppo = {}, {u: [] for u in VERSIONI}, {u: [] for u in VERSIONI}
        self.A = np.full((LUNGA, MAX_TITOLI), np.nan)               # |rendimento| / dollari scambiati
        self.P, self.caso = {}, {}
        rng = np.random.default_rng(20270102)
        self.voti_caso = rng.random((N_CASO, MAX_TITOLI), dtype=np.float32)
        for u in VERSIONI:
            self.P[u, "universo"] = Paniere(costi=0.0)
            for v in VARIANTI:
                self.P[u, v] = Paniere(costi=2.0 if v == "stress" else 1.0)
            self.P[u, "30 titoli"] = Paniere(commissione=1.0)
            self.P[u, "30 titoli"].utili = np.zeros(MAX_TITOLI)
            self.caso[u] = [Paniere(commissione=1.0) for _ in range(N_CASO)]
        self.universe_settings.resolution = Resolution.DAILY
        self.add_universe(self.seleziona)
        self.set_warm_up(timedelta(days=500))

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve la chiusura del giorno prima di tutte le azioni USA, anche poi delistate."""
        ieri = self.time - timedelta(days=1)
        mese = (ieri.year, ieri.month)
        # Primo giorno di borsa del mese: si guardano i dati, si compra alla chiusura dopo
        nuovo = mese != self.mese_visto
        self.mese_visto = mese
        rivedi = nuovo or (not self.is_warming_up and not self.avviato)
        self.R[:] = 0.0
        self.giorno += 1
        riga = self.L[self.giorno % ANNO]
        riga[:] = 0.0
        misura = self.A[self.giorno % LUNGA]
        misura[:] = np.nan
        visti = []
        for f in fondamentali:
            s = self.stati.get(f.symbol)
            scambi = f.dollar_volume
            if s is None:
                if (scambi < SCAMBI_MIN or f.symbol in self.esclusi
                        or not f.has_fundamental_data or len(self.stati) >= MAX_TITOLI):
                    continue
                if f.company_reference.country_id not in ("USA", "US"):
                    self.esclusi.add(f.symbol)
                    continue
                s = self.stati[f.symbol] = Stato(len(self.stati))
            prezzo = float(f.price)
            p = prezzo * float(f.price_factor) * float(f.split_factor)
            if p <= 0:
                continue
            s.visto = self.giorno
            s.chiuso = False
            if s.ultimo is not None:
                r = p / s.ultimo - 1
                if not SALTO[0] < r < SALTO[1]:
                    if not s.sospetto:          # si aspetta la conferma del giorno dopo
                        s.sospetto = True
                        self.anomalie += 1
                        continue
                    self.anomalie -= 1
                    self.confermati += 1
                s.sospetto = False
                self.R[s.i] = r
                riga[s.i] = math.log1p(r)
                if scambi > 0:
                    misura[s.i] = abs(r) / scambi
            s.prezzo, s.ultimo = prezzo, p
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
            if rivedi:
                visti.append((s, f))
        if nuovo:
            self.controlla_spariti()
        if not self.is_warming_up:
            self.avanza(mese)
        if rivedi and len(visti) > 100:
            self.revisione(ieri, visti)
        return []

    def controlla_spariti(self):
        """Ogni mese, prima della revisione: chi non ha un prezzo resta all'ultimo;
        se era in difficolta' perde un altro 30%. Se poi ricompare, la perdita si annulla."""
        for s in self.stati.values():
            if s.chiuso or s.ultimo is None or s.visto == self.giorno:
                continue
            s.chiuso = True
            self.spariti += 1
            if s.prezzo < PREZZO_MIN or float(self.L[:, s.i].sum()) < math.log(0.5):
                self.puniti += 1
                self.R[s.i] = -PERDITA_SPARITO
                s.ultimo *= 1 - PERDITA_SPARITO     # se ricompare, il conto torna

    def tutti(self):
        return list(self.P.values()) + [p for c in self.caso.values() for p in c]

    def avanza(self, mese):
        tutti = self.tutti()
        if mese != self.mese:
            if self.mese is not None:
                for p in tutti:
                    p.fine_mese()
            self.date_mesi.append(mese)
            self.tassi[mese] = float(self.risk_free_interest_rate_model.get_interest_rate(self.time)) / 12
        self.mese = mese
        for p in tutti:
            p.passo(self.R)
        if self.attesa is not None:             # segnale di ieri, comprato alla chiusura di oggi
            self.esegui(*self.attesa)
            self.attesa = None

    def on_data(self, data):
        if self.spy in data.bars:               # resta l'ultima chiusura di ogni mese
            b = data.bars[self.spy]
            self.spy_mesi[b.time.year, b.time.month] = float(b.close)

    # ================================================================ revisione
    def revisione(self, ieri, visti):
        idx, sett, cap, scambi = [], [], [], []
        for s, f in visti:
            if s.n < ANNO or s.sospetto or s.prezzo < PREZZO_MIN or s.scambi < SCAMBI_MIN:
                continue
            try:
                c, g = numero(f.market_cap), int(f.asset_classification.morningstar_sector_code)
            except Exception as e:
                k = str(e)[:60]
                self.errori[k] = self.errori.get(k, 0) + 1
                continue
            if not c > 0:
                continue
            idx.append(s.i)
            cap.append(c)
            sett.append(g)
            scambi.append(s.scambi)
            self.costo[s.i] = slippage(s.scambi)
        if self.is_warming_up or len(idx) < GRANDI:
            return
        idx, sett, cap, scambi = np.array(idx, int), np.array(sett), np.array(cap), np.array(scambi)
        corta = self.misura(idx, CORTA)
        lunga = self.misura(idx, LUNGA)
        pronti = {}
        for u in VERSIONI:
            k = np.argsort(-cap, kind="stable")[:GRANDI] if u == "GRANDI" else np.arange(len(idx))
            k = k[np.isfinite(corta[k])]
            self.conteggi[u].append(len(k))
            o = np.argsort(-corta[k], kind="stable")[:len(k) // 5]
            self.scambi_gruppo[u].append(float(np.median(scambi[k][o])))
            pronti[u] = (idx[k], corta[k], lunga[k], sett[k], cap[k])
        self.attesa = (ieri.month, pronti)

    def misura(self, idx, giorni):
        """Media degli ultimi giorni; servono almeno tre quarti dei valori."""
        righe = [(self.giorno - k) % LUNGA for k in range(giorni)]
        a = self.A[righe][:, idx]
        ok = np.isfinite(a)
        n = ok.sum(axis=0)
        return np.where(n >= 0.75 * giorni, np.where(ok, a, 0).sum(axis=0) / np.maximum(n, 1), np.nan)

    def esegui(self, mese, pronti):
        primo, self.avviato = not self.avviato, True
        for u, (idx, corta, lunga, sett, cap) in pronti.items():
            n = len(idx)
            o = np.argsort(-corta, kind="stable")
            lu = np.argsort(-np.where(np.isfinite(lunga), lunga, -1), kind="stable")
            # Neutro: il quinto meno scambiato dentro ognuna delle cinque fasce di dimensione
            neutro = []
            for fascia in np.array_split(np.argsort(cap, kind="stable"), 5):
                neutro.extend(fascia[np.argsort(-corta[fascia], kind="stable")][:len(fascia) // 5])
            self.P[u, "universo"].equipesa(idx, self.costo)
            for v, j in (("20%", o[:n // 5]), ("10%", o[:n // 10]), ("30%", o[:int(.3 * n)]),
                         ("63 giorni", lu[:n // 5]), ("stress", o[:n // 5]), ("coda", o[-(n // 5):]),
                         ("neutro", np.array(neutro, int))):
                self.P[u, v].equipesa(idx[j], self.costo)
            if primo or mese in (3, 6, 9, 12):
                self.P[u, "trimestre"].equipesa(idx[o[:n // 5]], self.costo)
            self.P[u, "30 titoli"].rivedi(idx, corta, sett, self.costo)
            for k, p in enumerate(self.caso[u]):
                p.rivedi(idx, self.voti_caso[k, idx], sett, self.costo)

    # ================================================================ rapporto
    @staticmethod
    def misure(r, tassi):
        r = np.array(r)
        x = r - tassi
        g = np.cumprod(1 + r)
        giu = math.sqrt(float(np.mean(np.minimum(x, 0) ** 2)))
        return (g[-1] ** (12 / len(r)) - 1, r.std(ddof=1) * math.sqrt(12),
                x.mean() / max(x.std(ddof=1), 1e-9) * math.sqrt(12),
                x.mean() / max(giu, 1e-9) * math.sqrt(12),
                float((g / np.maximum(np.maximum.accumulate(g), 1) - 1).min()))

    def on_end_of_algorithm(self):
        for p in self.tutti():
            p.fine_mese()
        anni_m = np.array([a for a, _ in self.date_mesi])
        spy = np.array([self.spy_mesi[a, m] / self.spy_mesi[(a, m - 1) if m > 1 else (a - 1, 12)] - 1
                        for a, m in self.date_mesi])
        tassi = np.array([self.tassi[k] for k in self.date_mesi])
        sem = np.array([2 * a + (m > 6) for a, m in self.date_mesi])
        self.scrivi(f"REPORT MENO SCAMBIATE v1 {INIZIO[0]}-{FINE[0]} mesi{len(spy)} titoli{len(self.stati)} "
                    f"anomalie{self.anomalie} confermati{self.confermati} spariti{self.spariti} puniti{self.puniti}")
        for k, n in list(self.errori.items())[:3]:
            self.scrivi(f"ERRORE {n} volte: {k}")
        ms = self.misure(spy, tassi)
        self.scrivi(f"SPY CAGR{ms[0]:.1%} vol{ms[1]:.1%} sharpe{ms[2]:.2f} sortino{ms[3]:.2f} calo{ms[4]:.0%}")
        prima = anni_m <= 2009
        sintesi = []
        for u in VERSIONI:
            c, d = np.array(self.conteggi[u]), np.array(self.scambi_gruppo[u]) / 1e6
            r0 = np.array(self.P[u, "universo"].mesi)
            a = self.misure(r0, tassi)
            self.scrivi(f"== {u} titoli {c.min()}-{c.max()} | universo senza costi CAGR{a[0]:.1%} vol{a[1]:.1%} "
                        f"sharpe{a[2]:.2f} calo{a[4]:.0%} | scambi mediani del gruppo {d[0]:.1f}->{d[-1]:.1f} mln")
            ex = {v: np.array(self.P[u, v].mesi) - r0 for v in VARIANTI}
            m = {v: media_t(ex[v]) for v in ex}
            (e, t), (e1, t1), (e2, t2) = m["20%"], media_t(ex["20%"][prima]), media_t(ex["20%"][~prima])
            ds = deflated(ex["20%"])
            self.scrivi(f"   20% extra{1200 * e:+.1f}%/a t{t:.2f} | 2001-09 {1200 * e1:+.1f} t{t1:.1f} "
                        f"| 2010-18 {1200 * e2:+.1f} t{t2:.1f} | giri{self.P[u, '20%'].giri / len(r0) * 12:.0%} deflated{ds:.0%}")
            self.scrivi("   " + " ".join(f"{v}:{1200 * m[v][0]:+.1f}(t{m[v][1]:.1f})" for v in ex if v != "20%"))
            p = self.P[u, "30 titoli"]
            r = np.array(p.mesi)
            a = self.misure(r, tassi)
            x, y = spy - tassi, r - tassi
            beta = float(np.cov(x, y, ddof=1)[0, 1] / max(x.var(ddof=1), 1e-12))
            al, ta = media_t(y - beta * x)
            fin = np.array([q.valore() for q in self.caso[u]])
            batte = float((fin < p.valore()).mean())
            q = np.quantile(fin, [.05, .5, .95])
            self.scrivi(f"   30 titoli CAGR{a[0]:.1%} vol{a[1]:.1%} sharpe{a[2]:.2f} sortino{a[3]:.2f} "
                        f"calo{a[4]:.0%} beta{beta:.2f} alpha{1200 * al:+.1f} t{ta:.1f} "
                        f"giri{p.giri / len(r) * 12:.0%} fine{p.valore():.0f}")
            self.scrivi(f"   caso 5/50/95 {q[0]:.0f}/{q[1]:.0f}/{q[2]:.0f} batte{batte:.0%}")
            # Avvisi: margine dello Sharpe, peso dei 5 titoli migliori, fasi di mercato (semestri di SPY)
            se = math.sqrt((1 + a[2] ** 2 / 24) / len(r)) * math.sqrt(12)
            top = float(np.sort(p.utili)[-5:].sum() / max(abs(p.valore() - 10000), 1))
            lg = {"su": 0.0, "piatto": 0.0, "giu": 0.0}
            for k in sorted(set(sem.tolist())):
                w = np.prod(1 + spy[sem == k]) - 1
                lg["su" if w > .05 else "giu" if w < -.05 else "piatto"] += float(np.log1p(r[sem == k]).sum())
            tl = sum(lg.values())
            self.scrivi(f"   AVVISI sharpe {a[2] - 1.96 * se:.2f}/{a[2] + 1.96 * se:.2f} primi5 {top:.0%} dell'utile "
                        f"| crescita log totale{tl:+.2f} " + " ".join(f"{k}{v:+.2f}" for k, v in lg.items()))
            esiti = [t > 3, e1 > 0 and e2 > 0,
                     sum(m[v][0] > 0 for v in ("10%", "30%", "trimestre", "63 giorni")) >= 3,
                     a[0] >= 0.10 and a[0] > ms[0] and a[2] > ms[2] and batte >= 0.95,
                     m["stress"][0] > 0, m["coda"][0] < 0, ds > 0.95]
            self.scrivi("   CRITERI " + " ".join(f"{n + 1}:{'SI' if s else 'NO'}" for n, s in enumerate(esiti))
                        + (" -> PROMOSSA" if all(esiti) else f" -> NO ({sum(esiti)} su 7)"))
            sintesi.append((all(esiti), t, u))
            self.scrivi("   ANNI " + " ".join(f"{j % 100:02d}:{100 * (np.prod(1 + r[anni_m == j]) - 1):.0f}"
                                              for j in sorted(set(anni_m.tolist()))))
        self.scrivi("SPY ANNI " + " ".join(f"{j % 100:02d}:{100 * (np.prod(1 + spy[anni_m == j]) - 1):.0f}"
                                           for j in sorted(set(anni_m.tolist()))))
        ok = [s for s in sintesi if s[0]]
        self.scrivi("ESITO " + (f"passa alla fase 2: {max(ok)[2]}" if ok else "nessuna versione promossa"))
        self.scrivi("FINE REPORT")

    def scrivi(self, testo):
        """Il piano gratuito concede 10 KB di log per test: non si superano."""
        self.usati += len(testo) + 22
        if self.usati < 9300:
            self.log(testo)
