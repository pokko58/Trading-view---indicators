# region imports
from AlgorithmImports import *
import math
import numpy as np
from collections import defaultdict
# endregion

# =====================================================================
#  STRATEGIA SORPRESA SUGLI UTILI (azioni USA, solo test, mai ordini reali)
#  Le uniche righe da cambiare tra un test e l'altro sono queste 3.
# =====================================================================
PERIODO = "PROVA"          # "PROVA" (solo 2012, controllo rapido) | "IN_SAMPLE" (2005-2019)
                           # "OUT_OF_SAMPLE" (2020-2026): si apre UNA volta sola, alla fine
VARIANTE = "DOPPIO"        # "DOPPIO" = balzo + utili | "SHOCK" = solo balzo | "UTILI" = solo utili
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

DATE = {"PROVA": ((2012, 1, 3), (2012, 12, 31)),
        "IN_SAMPLE": ((2005, 1, 3), (2019, 12, 31)),
        "OUT_OF_SAMPLE": ((2020, 1, 2), (2026, 11, 30))}
MOLTIPLICA_COSTI = {"OTTIMISTICO": 0.5, "BASE": 1.0, "STRESS": 2.0}[COSTI]

# Regole fissate il 25/12/2026, prima di qualsiasi risultato
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
Z_MIN = 3.0                # balzo oltre il mercato, in multipli della volatilita' normale
VOLUME_MIN = 3.0           # scambi del giorno / media a 50 giorni
FINESTRA = 35              # giorni di borsa massimi tra balzo e bilancio
SORPRESA_FORTE = 0.005     # variante UTILI: aumento dell'utile / capitalizzazione
DURATA = 60                # giorni di borsa in posizione
STOP = 0.20                # uscita se la chiusura e' il 20% sotto l'ingresso
MAX_POSIZIONI = 10
PICCOLA = 2_000_000_000    # sotto questa capitalizzazione e' una societa' piccola
N_CASO = 200               # portafogli casuali di confronto
MAX_TITOLI = 40000


def slippage(scambi):
    """Costo per lato: i titoli poco scambiati costano di piu'."""
    base = 0.001 if scambi > 20e6 else 0.0025 if scambi > 5e6 else 0.005
    return base * MOLTIPLICA_COSTI


def valido(x):
    return x is not None and math.isfinite(x)


def media_t(v):
    n = len(v)
    if n < 3:
        return 0.0, 0.0
    m, s = float(np.mean(v)), float(np.std(v, ddof=1))
    return m, (m / (s / math.sqrt(n)) if s > 0 else 0.0)


def regressione(y, x):
    """Alpha mensile, beta e t dell'alpha."""
    y, x = np.array(y), np.array(x)
    n = len(y)
    if n < 6 or x.std() < 1e-9 or y.std() < 1e-9:
        return 0.0, 0.0, 0.0
    beta = float(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())
    alpha = float(y.mean() - beta * x.mean())
    s2 = ((y - alpha - beta * x) ** 2).sum() / (n - 2)
    se = math.sqrt(s2 * (1 / n + x.mean() ** 2 / ((x - x.mean()) ** 2).sum()))
    return alpha, beta, (alpha / se if se > 0 else 0.0)


class Stato:
    """Quello che ricordiamo di ogni titolo, usando solo dati gia' noti."""
    __slots__ = ("i", "symbol", "ultimo", "giorno", "n", "var", "scambi", "balzo",
                 "crollo", "utili", "cap", "prezzo")

    def __init__(self, i, symbol):
        self.i, self.symbol = i, symbol
        self.ultimo = None      # ultimo prezzo rettificato per dividendi e split
        self.giorno = -1
        self.n = 0
        self.var = 0.0
        self.scambi = 0.0
        self.balzo = None       # (giorno, z, rapporto volume, prezzo prima del balzo)
        self.crollo = None
        self.utili = {}         # fine trimestre -> utile netto trimestrale
        self.cap = 0.0
        self.prezzo = 0.0


class Posizione:
    def __init__(self):
        self.entrata = None
        self.giorni = 0
        self.data = None
        self.spy = None
        self.uscita = None


class SorpresaUtili(QCAlgorithm):

    def initialize(self):
        if VARIANTE not in ("DOPPIO", "SHOCK", "UTILI"):
            raise ValueError("VARIANTE deve essere DOPPIO, SHOCK oppure UTILI")
        inizio, fine = DATE[PERIODO]
        self.set_start_date(*inizio)
        self.set_end_date(*fine)
        self.set_cash(10000)
        self.set_brokerage_model(BrokerageName.INTERACTIVE_BROKERS_BROKERAGE,
                                 AccountType.MARGIN)
        self.settings.free_portfolio_value_percentage = 0.02
        self.spy = self.add_equity("SPY", Resolution.DAILY, leverage=1).symbol
        self.set_benchmark(self.spy)

        self.stati = {}
        self.per_indice = []
        self.oggi = 0                           # contatore dei giorni di borsa
        self.settimana = None
        self.R = np.zeros(MAX_TITOLI)           # rendimenti dell'ultimo giorno
        self.idonei = np.zeros(MAX_TITOLI, bool)
        self.piccole = np.zeros(MAX_TITOLI, bool)
        self.costo_titolo = np.zeros(MAX_TITOLI)
        self.scaduti = np.full(MAX_TITOLI, -1)
        self.fine_evento = {}                   # paniere -> ultimo giorno attivo per titolo
        self.inizio_evento = {}
        self.eventi = defaultdict(int)
        self.costi_eventi = defaultdict(float)
        self.titoli_paniere = defaultdict(list)
        self.crescita_paniere = {}              # accumulo nel mese in corso
        self.mesi_panieri = defaultdict(list)   # paniere -> [(mese, r, universo)]
        self.crescita_universo = 1.0
        self.mese_panieri = None

        self.segnali = []                       # [(forza, symbol)] della settimana
        self.posizioni = {}
        self.operazioni = []
        self.mesi = []
        self.ultimo_mese = None
        self.esposizione = []
        self.rifiutati = 0
        self.nuovi_bilanci = 0
        self.conta_universo = []
        self.anomalie = 0

        rng = np.random.default_rng(20261225)
        self.rng = rng
        self.caso_titolo = np.full((N_CASO, MAX_POSIZIONI), -1)
        self.caso_valore = np.zeros((N_CASO, MAX_POSIZIONI))
        self.caso_entrata = np.ones((N_CASO, MAX_POSIZIONI))
        self.caso_giorni = np.zeros((N_CASO, MAX_POSIZIONI), int)
        self.caso_cassa = np.full(N_CASO, 10000.0)

        self.universe_settings.resolution = Resolution.DAILY
        self.universe_settings.leverage = 1
        self.add_universe(self.seleziona)
        self.set_warm_up(timedelta(days=420))

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve i dati di chiusura del giorno prima di tutte le azioni USA."""
        self.oggi += 1
        oggi = self.oggi
        self.R[:] = 0.0
        balzi, somma, conta = [], 0.0, 0
        visti = []
        for f in fondamentali:
            scambi = f.dollar_volume
            s = self.stati.get(f.symbol)
            if s is None:
                if scambi < SCAMBI_MIN or not f.has_fundamental_data:
                    continue
                if len(self.per_indice) >= MAX_TITOLI:
                    continue
                s = Stato(len(self.per_indice), f.symbol)
                self.stati[f.symbol] = s
                self.per_indice.append(s)
            prezzo = float(f.price)
            p = prezzo * float(f.price_factor) * float(f.split_factor)
            if p <= 0:
                continue
            s.prezzo = prezzo
            precedente, s.ultimo, s.giorno = s.ultimo, p, oggi
            visti.append((s, f))
            if precedente is None:
                s.scambi = scambi
                continue
            r = p / precedente - 1
            if abs(r) > 3.0:                    # oltre +300% in un giorno: dato sospetto
                self.anomalie += 1
                r = 0.0
            self.R[s.i] = r
            if self.idonei[s.i]:                # idoneo in base ai dati di ieri
                somma += r
                conta += 1
            if s.n >= 60 and self.idonei[s.i] and scambi >= 2 * s.scambi:
                balzi.append((s, r, math.sqrt(s.var), scambi / s.scambi, precedente))
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.var += peso * (r * r - s.var)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
        mercato = somma / conta if conta else 0.0

        nuovi_balzi = []
        for s, r, vol, rapporto, prima in balzi:
            if vol <= 0:
                continue
            z = (r - mercato) / vol
            if z >= 2:
                if s.balzo is None or oggi - s.balzo[0] > FINESTRA or z >= s.balzo[1]:
                    s.balzo = (oggi, z, rapporto, prima)
            elif z <= -2:
                if s.crollo is None or oggi - s.crollo[0] > FINESTRA or z <= s.crollo[1]:
                    s.crollo = (oggi, z, rapporto, prima)

        self.aggiorna_panieri(mercato)
        self.aggiorna_caso()

        self.idonei[:] = False
        for s, f in visti:
            if s.n >= 60 and s.prezzo >= PREZZO_MIN and s.scambi >= SCAMBI_MIN:
                self.idonei[s.i] = True

        # una volta a settimana, sui dati del venerdi': bilanci, segnali, estrazioni a caso
        # (i dati del venerdi' arrivano sabato: +2 giorni li assegna alla settimana nuova)
        settimana = (self.time + timedelta(days=2)).isocalendar()[:2]
        if settimana == self.settimana:
            return Universe.UNCHANGED
        self.settimana = settimana
        for s, f in visti:
            if self.idonei[s.i]:
                self.costo_titolo[s.i] = slippage(s.scambi)
        bilanci = self.leggi_bilanci(visti)
        self.registra_segnali(bilanci, visti)
        self.conta_universo.append(int(self.idonei.sum()))
        if not self.is_warming_up:
            self.riempi_caso()
        voluti = {k for _, k in self.segnali[:3 * MAX_POSIZIONI]}
        return list(voluti | set(self.posizioni))

    # ------------------------------------------------------------- bilanci
    @staticmethod
    def fine_trimestre(f):
        bilancio = f.financial_statements
        for campo in (bilancio.income_statement.period_ending_date, bilancio.period_ending_date):
            d = campo.three_months
            if d is not None and d.year > 1990:
                return d
        return None

    def leggi_bilanci(self, visti):
        """Trimestri comparsi nell'ultima settimana, con la sorpresa sull'utile."""
        bilanci = {}
        for s, f in visti:
            if not self.idonei[s.i]:
                continue
            cap = float(f.market_cap)
            if cap > 0:
                s.cap = cap
                self.piccole[s.i] = cap < PICCOLA
            fine = self.fine_trimestre(f)
            if fine is None or fine in s.utili:
                continue
            utile = f.financial_statements.income_statement.net_income.three_months
            if not valido(utile):
                continue
            s.utili[fine] = utile
            eta = (self.time - fine).days
            if not 0 < eta <= 135 or s.cap <= 0:
                continue
            anno_prima = [u for d, u in s.utili.items() if 350 <= (fine - d).days <= 380]
            if not anno_prima:
                continue
            bilanci[s.i] = (utile - anno_prima[0]) / s.cap
            self.nuovi_bilanci += 1
        return bilanci

    # ------------------------------------------------------------- segnali
    def registra_segnali(self, bilanci, visti):
        oggi = self.oggi
        segnali = []
        for s, _ in visti:
            if not self.idonei[s.i]:
                continue
            i, b, c, sorpresa = s.i, s.balzo, s.crollo, bilanci.get(s.i)
            taglia = "piccole" if self.piccole[i] else "grandi"
            # SHOCK: balzo avvenuto nell'ultima settimana
            if b and oggi - b[0] < 5:
                z, v = b[1], b[2]
                self.evento("S z2", i, z >= 2 and v >= VOLUME_MIN)
                self.evento("S z4", i, z >= 4 and v >= VOLUME_MIN)
                if z >= Z_MIN and v >= VOLUME_MIN:
                    self.evento("S BASE", i)
                    self.evento("S " + taglia, i)
                    self.evento("S 20g", i, durata=20)
                    self.evento("S 120g", i, durata=120)
                    if VARIANTE == "SHOCK":
                        segnali.append((z, s.symbol))
            if sorpresa is None:
                continue
            # UTILI: solo il bilancio
            self.evento("U 0.2%", i, sorpresa >= 0.002)
            self.evento("U 1%", i, sorpresa >= 0.01)
            if sorpresa >= SORPRESA_FORTE:
                self.evento("U BASE", i)
                self.evento("U " + taglia, i)
                if VARIANTE == "UTILI":
                    segnali.append((sorpresa, s.symbol))
            # DOPPIO: bilancio migliore di un anno fa, preceduto da un balzo non annullato
            if sorpresa > 0 and b and oggi - b[0] <= FINESTRA and s.ultimo > b[3]:
                z, v = b[1], b[2]
                self.evento("D z2", i, v >= VOLUME_MIN)
                self.evento("D z4", i, z >= 4 and v >= VOLUME_MIN)
                self.evento("D vol2", i, z >= Z_MIN)
                self.evento("D vol5", i, z >= Z_MIN and v >= 5)
                if z >= Z_MIN and v >= VOLUME_MIN:
                    self.evento("D BASE", i)
                    self.evento("D " + taglia, i)
                    self.evento("D 20g", i, durata=20)
                    self.evento("D 120g", i, durata=120)
                    self.evento("D 0.2%", i, sorpresa >= 0.002)
                    self.evento("D liquide", i, s.scambi >= 5e6)
                    if VARIANTE == "DOPPIO":
                        segnali.append((z, s.symbol))
            # Controprova: crollo + utili in calo deve rendere MENO del mercato
            if (sorpresa < 0 and c and oggi - c[0] <= FINESTRA and s.ultimo < c[3]
                    and c[1] <= -Z_MIN and c[2] >= VOLUME_MIN):
                self.evento("NEGATIVO", i)
        segnali.sort(key=lambda x: x[0], reverse=True)
        self.segnali = segnali

    def evento(self, nome, i, condizione=True, durata=DURATA):
        """Mette il titolo nel paniere dalla chiusura di oggi, per 'durata' giorni."""
        if not condizione:
            return
        if nome not in self.fine_evento:
            self.fine_evento[nome] = np.full(MAX_TITOLI, -1)
            self.inizio_evento[nome] = np.zeros(MAX_TITOLI, int)
        # la selezione di oggi vede la chiusura di ieri; si compra alla chiusura di oggi,
        # quindi il primo rendimento e' quello che si vede tra due selezioni
        if self.fine_evento[nome][i] < self.oggi:
            self.inizio_evento[nome][i] = self.oggi + 2
            if not self.is_warming_up:
                self.eventi[nome] += 1
                self.costi_eventi[nome] += 2 * self.costo_titolo[i] / durata
        self.fine_evento[nome][i] = self.oggi + 1 + durata

    # ----------------------------------------- panieri equipesati, senza costi
    def aggiorna_panieri(self, mercato):
        if self.is_warming_up:
            return
        # la selezione vede i dati di ieri: il mese e' quello di ieri
        ieri = self.time - timedelta(days=1)
        mese = (ieri.year, ieri.month)
        if self.mese_panieri is None:
            self.mese_panieri = mese
        if mese != self.mese_panieri:
            self.chiudi_mese_panieri()
            self.mese_panieri = mese
        self.crescita_universo *= 1 + mercato
        for nome, fine in self.fine_evento.items():
            attivi = (fine >= self.oggi) & (self.inizio_evento[nome] <= self.oggi)
            n = int(attivi.sum())
            r = float(self.R[attivi].mean()) if n else mercato
            self.crescita_paniere[nome] = self.crescita_paniere.get(nome, 1.0) * (1 + r)
            self.titoli_paniere[nome].append(n)

    def chiudi_mese_panieri(self):
        for nome, g in self.crescita_paniere.items():
            self.mesi_panieri[nome].append((self.mese_panieri, g - 1, self.crescita_universo - 1))
        self.crescita_paniere = {}
        self.crescita_universo = 1.0

    # --------------------------- 200 portafogli con titoli estratti a caso
    def aggiorna_caso(self):
        """Stesse regole del portafoglio (10 titoli, 60 giorni, stop), scelta casuale."""
        if self.is_warming_up:
            return
        T, V = self.caso_titolo, self.caso_valore
        dentro = T >= 0
        self.caso_giorni[dentro] += 1
        muove = dentro & (self.caso_giorni >= 2)
        V[muove] *= 1 + self.R[T[muove]]
        fuori = dentro & ((self.caso_giorni >= DURATA + 1)
                          | (V <= (1 - STOP) * self.caso_entrata))
        incasso = np.where(fuori, V * (1 - self.costo_titolo[T]) - 1.0, 0.0)
        self.caso_cassa += incasso.sum(axis=1)
        V[fuori] = 0.0
        T[fuori] = -1

    def riempi_caso(self):
        scelte = np.flatnonzero(self.idonei)
        if len(scelte) < 50:
            return
        T, V = self.caso_titolo, self.caso_valore
        for k in range(N_CASO):
            liberi = np.flatnonzero(T[k] < 0)
            if len(liberi) == 0:
                continue
            totale = self.caso_cassa[k] + V[k].sum()
            for j in liberi:
                importo = min(0.97 * totale / MAX_POSIZIONI, 0.98 * self.caso_cassa[k])
                i = int(self.rng.choice(scelte))
                if importo < 0.02 * totale or i in T[k]:
                    continue
                netto = importo - 1.0
                netto /= 1 + self.costo_titolo[i]
                self.caso_cassa[k] -= importo
                T[k, j], V[k, j] = i, netto
                self.caso_entrata[k, j], self.caso_giorni[k, j] = netto, 0

    # ===================================================== portafoglio reale
    def on_securities_changed(self, changes):
        for sec in changes.added_securities:
            s = self.stati.get(sec.symbol)
            if s is not None:
                sec.set_slippage_model(ConstantSlippageModel(slippage(s.scambi)))

    def on_data(self, data):
        if self.is_warming_up or self.spy not in data.bars:
            return
        self.fine_mese()
        self.controlla_uscite(data)
        self.controlla_entrate(data)
        self.esposizione.append(self.portfolio.total_holdings_value
                                / self.portfolio.total_portfolio_value)

    def fine_mese(self):
        spy = self.securities[self.spy].price
        ora = (self.time.year, self.time.month)
        capitale = self.portfolio.total_portfolio_value
        if self.ultimo_mese is None:
            self.ultimo_mese = (ora, capitale, spy)
        elif ora != self.ultimo_mese[0]:
            tasso = self.risk_free_interest_rate_model.get_interest_rate(self.time) / 12
            self.mesi.append((self.ultimo_mese[0], capitale / self.ultimo_mese[1] - 1,
                              spy / self.ultimo_mese[2] - 1, tasso))
            self.ultimo_mese = (ora, capitale, spy)

    def controlla_uscite(self, data):
        for simbolo, p in list(self.posizioni.items()):
            if p.entrata is None:
                continue
            p.giorni += 1
            if p.uscita or simbolo not in data.bars:
                continue
            if data.bars[simbolo].close <= (1 - STOP) * p.entrata:
                self.esci(simbolo, p, "S")
            elif p.giorni >= DURATA:
                self.esci(simbolo, p, "D")

    def esci(self, simbolo, p, motivo):
        p.uscita = motivo
        self.market_on_open_order(simbolo, -self.portfolio[simbolo].quantity, tag=motivo)

    def controlla_entrate(self, data):
        """Lunedi' dopo la chiusura; gli ordini partono all'apertura di martedi'."""
        segnali, self.segnali = self.segnali, []
        capitale = self.portfolio.total_portfolio_value
        disponibile = 0.97 * capitale - self.portfolio.total_holdings_value
        posti = MAX_POSIZIONI - len(self.posizioni)
        for _, simbolo in segnali:
            if posti <= 0:
                break
            if simbolo in self.posizioni or simbolo not in data.bars:
                continue
            prezzo = data.bars[simbolo].close
            importo = min(0.97 * capitale / MAX_POSIZIONI, disponibile)
            quantita = int(importo / prezzo)
            if quantita < 1 or importo < 0.02 * capitale:
                continue
            self.posizioni[simbolo] = Posizione()
            self.market_on_open_order(simbolo, quantita)
            disponibile -= quantita * prezzo
            posti -= 1

    def on_order_event(self, evento):
        p = self.posizioni.get(evento.symbol)
        if p is None:
            return
        if evento.status in (OrderStatus.INVALID, OrderStatus.CANCELED):
            self.rifiutati += 1
            if p.entrata is None:
                del self.posizioni[evento.symbol]
            else:
                p.uscita = None
        elif evento.status == OrderStatus.FILLED:
            spy = self.securities[self.spy]
            if evento.fill_quantity > 0:
                p.entrata, p.data, p.spy = evento.fill_price, self.time, spy.open
            elif p.entrata:
                r = evento.fill_price / p.entrata - 1
                self.operazioni.append((r, r - (spy.open / p.spy - 1), p.uscita or "L",
                                        (self.time - p.data).days))
                del self.posizioni[evento.symbol]

    # ============================================================== rapporto
    def on_end_of_algorithm(self):
        self.usati = 0
        if self.crescita_paniere:
            self.chiudi_mese_panieri()
        finale = self.portfolio.total_portfolio_value
        caso = np.sort(self.caso_cassa + self.caso_valore.sum(axis=1))
        batte = float((caso < finale).mean())
        self.scrivi(f"REPORT v1 {PERIODO} {VARIANTE} {COSTI}")
        y = [a - c for _, a, _, c in self.mesi]
        x = [b - c for _, _, b, c in self.mesi]
        alpha, beta, t_alpha = regressione(y, x)
        sharpe = [float(np.mean(v) / np.std(v, ddof=1) * math.sqrt(12))
                  if len(v) > 2 and np.std(v) > 1e-9 else 0.0 for v in (y, x)]
        espo = float(np.mean(self.esposizione)) if self.esposizione else 0.0
        self.scrivi(f"FINE cap{finale:.0f} mesi{len(y)} sharpe{sharpe[0]:.2f} spy{sharpe[1]:.2f} "
                    f"alpha{alpha * 1200:.1f}%/a t{t_alpha:.2f} beta{beta:.2f} espo{espo:.2f} "
                    f"comm{self.portfolio.total_fees:.0f} rifiutati{self.rifiutati}")
        rr = [o[0] for o in self.operazioni]
        vinte, perse = [r for r in rr if r > 0], [r for r in rr if r <= 0]
        extra, t_extra = media_t([o[1] for o in self.operazioni])
        self.scrivi(f"OPER n{len(rr)} vinte{len(vinte)} "
                    f"mediaV{100 * float(np.mean(vinte)) if vinte else 0:.1f} "
                    f"mediaP{100 * float(np.mean(perse)) if perse else 0:.1f} "
                    f"extraSPY{100 * extra:.2f}% t{t_extra:.2f}")
        self.scrivi("CASO batte{:.0%} cap5/50/95 {:.0f}/{:.0f}/{:.0f}".format(
            batte, *np.quantile(caso, [0.05, 0.5, 0.95])))
        self.scrivi(f"DATI titoli{len(self.stati)} universo{int(np.mean(self.conta_universo or [0]))} "
                    f"bilanci{self.nuovi_bilanci} anomalie{self.anomalie}")
        base = f"{VARIANTE[0]} BASE"
        for nome in sorted(self.mesi_panieri):
            righe = self.mesi_panieri[nome]
            m, t, netto, t_netto = self.sintesi(nome, righe)
            self.scrivi(f"P {nome} ev{self.eventi[nome]} n{np.mean(self.titoli_paniere[nome]):.0f} "
                        f"ex{m:.1f}%/a t{t:.1f} netto{netto:.1f} t{t_netto:.1f}")
            if nome == base:
                self.set_summary_statistic("Extra netto annuo", f"{netto:.1f}%")
                self.set_summary_statistic("t dell'extra netto (serve > 3)", f"{t_netto:.2f}")
        for nome in ("D BASE", "S BASE", "U BASE", "NEGATIVO"):
            for da, a in ((2005, 2009), (2010, 2014), (2015, 2019), (2020, 2022), (2023, 2026)):
                righe = [r for r in self.mesi_panieri.get(nome, []) if da <= r[0][0] <= a]
                if len(righe) >= 12:
                    m, t, netto, t_netto = self.sintesi(nome, righe)
                    self.scrivi(f"Q {nome} {da}-{a} ex{m:.1f} t{t:.1f} netto{netto:.1f} t{t_netto:.1f}")
        self.set_summary_statistic("Batte portafogli a caso", f"{batte:.0%}")
        self.set_summary_statistic("Alpha annuo vs SPY", f"{alpha * 1200:.1f}%")
        self.set_summary_statistic("Operazioni chiuse", str(len(rr)))
        self.blocchi("M ", [f"{a * 1000:.0f}/{b * 1000:.0f}" for _, a, b, _ in self.mesi])
        self.blocchi("T ", [f"{r * 1000:.0f}{m}{g}" for r, _, m, g in self.operazioni])
        self.scrivi("FINE REPORT", riserva=0)

    def sintesi(self, nome, righe):
        """Extra annuo del paniere sull'universo, lordo e al netto dei costi stimati."""
        costo = self.costi_eventi[nome] / max(self.eventi[nome], 1) * 21     # al mese
        diff = [r - u for _, r, u in righe]
        m, t = media_t(diff)
        netto, t_netto = media_t([d - costo for d in diff])
        return m * 1200, t, netto * 1200, t_netto

    def blocchi(self, testa, pezzi):
        riga = testa
        for p in pezzi:
            if len(riga) + len(p) > 175:
                self.scrivi(riga)
                riga = testa
            riga += p + " "
        if riga != testa:
            self.scrivi(riga)

    def scrivi(self, testo, riserva=80):
        """Il piano gratuito concede 10 KB di log per test: non si superano."""
        costo = len(testo) + 22
        if self.usati + costo > 9900 - riserva:
            return
        self.usati += costo
        self.log(testo)
