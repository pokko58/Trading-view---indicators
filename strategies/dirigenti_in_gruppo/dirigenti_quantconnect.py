# region imports
from AlgorithmImports import *
import math
import re
from bisect import bisect_right
import numpy as np
from collections import defaultdict
# endregion

# =====================================================================
#  STRATEGIA DIRIGENTI CHE COMPRANO IN GRUPPO (azioni USA, solo test, mai ordini reali)
#  Le uniche righe da cambiare tra un test e l'altro sono queste 2.
# =====================================================================
PERIODO = "PROVA"          # "PROVA" (solo controllo dei dati: nessun acquisto, nessun rendimento)
                           # "IN_SAMPLE" (luglio 2014 - 2021)
                           # "OUT_OF_SAMPLE" (2022-2026): si apre UNA volta sola, alla fine
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

DATE = {"PROVA": ((2014, 7, 1), (2022, 6, 30)),
        "IN_SAMPLE": ((2014, 7, 1), (2021, 12, 31)),
        "OUT_OF_SAMPLE": ((2022, 1, 3), (2026, 11, 30))}
MOLTIPLICA_COSTI = {"OTTIMISTICO": 0.5, "BASE": 1.0, "STRESS": 2.0}[COSTI]

# Regole fissate il 30/12/2026, prima di qualsiasi risultato
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
RITARDO = 3                # giorni di borsa di attesa: la legge concede 2 giorni per comunicare
FINESTRA = 21              # acquisti dell'ultimo mese di borsa
DIRIGENTI_MIN = 2          # persone diverse che comprano
VALORE_MIN = 10_000        # dollari spesi da ognuna
TOLLERANZA = 0.05          # prezzo pagato vicino a quello di mercato: esclude premi e opzioni
GEMELLI = 5                # titoli simili senza acquisti, per ogni segnale
DURATA = 126               # giorni di borsa in posizione (circa 6 mesi)
STOP = 0.30                # uscita se la chiusura e' il 30% sotto l'ingresso
MAX_POSIZIONI = 20
SALTO = (-0.75, 3.0)       # movimenti di un giorno oltre questi limiti vanno confermati
PICCOLA = 2_000_000_000    # sotto questa capitalizzazione e' una societa' piccola
N_CASO = 200               # portafogli casuali di confronto
MAX_TITOLI = 40000
CODICI_DAL = datetime(2021, 5, 14).date()   # da qui i dati dicono anche il tipo di operazione
# Fondi, trust e societa' non sono dirigenti che usano soldi propri
ENTE = re.compile(r"\b(LLC|LP|LLP|INC|CORP|LTD|FUNDS?|PARTNERS|PARTNERSHIP|CAPITAL|TRUST|HOLDINGS?"
                  r"|MANAGEMENT|GROUP|INVEST\w*|ADVISORS?|ASSOCIATES|PLC|COMPANY|BANK|GMBH|ESOP)\b")


def slippage(scambi):
    base = 0.001 if scambi > 20e6 else 0.0025 if scambi > 5e6 else 0.005
    return base * MOLTIPLICA_COSTI


def media_t(v):
    n = len(v)
    if n < 3:
        return 0.0, 0.0
    m, s = float(np.mean(v)), float(np.std(v, ddof=1))
    return m, (m / (s / math.sqrt(n)) if s > 0 else 0.0)


def regressione(y, x):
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
    __slots__ = ("i", "symbol", "ultimo", "giorno", "n", "var", "scambi", "cap", "prezzo",
                 "massimi", "sospetto", "chiusure", "righe")

    def __init__(self, i, symbol):
        self.i, self.symbol = i, symbol
        self.ultimo = None      # ultimo prezzo rettificato per dividendi e split
        self.giorno = -1
        self.n = 0
        self.var = 0.0
        self.scambi = 0.0
        self.chiusure = {}      # ultime chiusure non rettificate, per giorno di borsa
        self.righe = []         # acquisti e vendite dei dirigenti
        self.massimi = []       # massimo di ognuna delle ultime 52 settimane
        self.sospetto = False
        self.cap = 0.0
        self.prezzo = 0.0


class Posizione:
    def __init__(self):
        self.entrata = None
        self.giorni = 0
        self.data = None
        self.spy = None
        self.uscita = None


class DirigentiInGruppo(QCAlgorithm):

    def initialize(self):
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
        self.esclusi = set()                    # societa' non USA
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
        self.calendario = []                    # date dei giorni di borsa visti
        self.in_attesa = []                     # righe appena arrivate sui dirigenti
        self.ultima_decisione = 0
        self.conta_universo = []
        self.anomalie = 0                       # salti non confermati il giorno dopo: scartati
        self.confermati = 0                     # salti confermati: tenuti
        self.qualita = defaultdict(lambda: defaultdict(int))    # anno -> conteggi
        self.titoli_anno = defaultdict(set)
        self.titoli_righe = defaultdict(set)
        self.ritardi = defaultdict(int)
        self.esempi = []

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
        self.add_universe(QuiverInsiderTradingUniverse, "QuiverInsiderTradingUniverse",
                          Resolution.DAILY, self.ricevi_dirigenti)
        self.set_warm_up(timedelta(days=420))

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve i dati di chiusura del giorno prima di tutte le azioni USA."""
        self.oggi += 1
        oggi = self.oggi
        self.calendario.append((self.time - timedelta(days=1)).date())
        self.R[:] = 0.0
        somma, conta = 0.0, 0
        visti = []
        # la settimana cambia con i dati del venerdi', che arrivano sabato
        settimana = (self.time + timedelta(days=2)).isocalendar()[:2]
        nuova = settimana != self.settimana
        for f in fondamentali:
            scambi = f.dollar_volume
            s = self.stati.get(f.symbol)
            if s is None:
                if (scambi < SCAMBI_MIN or f.symbol in self.esclusi
                        or not f.has_fundamental_data):
                    continue
                if f.company_reference.country_id not in ("USA", "US"):
                    self.esclusi.add(f.symbol)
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
            s.prezzo = prezzo
            s.chiusure[oggi] = prezzo
            s.chiusure.pop(oggi - 12, None)
            precedente, s.ultimo, s.giorno = s.ultimo, p, oggi
            visti.append((s, f))
            if nuova or not s.massimi:
                s.massimi = s.massimi[-51:] + [p]
            elif p > s.massimi[-1]:
                s.massimi[-1] = p
            if precedente is None:
                s.scambi = scambi
                continue
            self.R[s.i] = r
            if self.idonei[s.i]:                # idoneo in base ai dati di ieri
                somma += r
                conta += 1
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.var += peso * (r * r - s.var)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
        mercato = somma / conta if conta else 0.0

        self.leggi_dirigenti()
        if PERIODO != "PROVA":
            self.aggiorna_panieri(mercato)
            self.aggiorna_caso()

        self.idonei[:] = False
        for s, f in visti:
            if s.n >= 252 and s.prezzo >= PREZZO_MIN and s.scambi >= SCAMBI_MIN:
                self.idonei[s.i] = True

        # una volta a settimana, sui dati del venerdi': segnali ed estrazioni a caso
        if not nuova:
            return Universe.UNCHANGED
        self.settimana = settimana
        for s, f in visti:
            if self.idonei[s.i]:
                self.costo_titolo[s.i] = slippage(s.scambi)
                s.cap = float(f.market_cap)
                self.piccole[s.i] = 0 < s.cap < PICCOLA
                self.titoli_anno[self.calendario[-1].year].add(s.i)
        if PERIODO == "PROVA":
            return []
        self.cerca_gruppi(visti)
        self.conta_universo.append(int(self.idonei.sum()))
        if not self.is_warming_up:
            self.riempi_caso()
        voluti = {k for _, k in self.segnali[:3 * MAX_POSIZIONI]}
        return list(voluti | set(self.posizioni))

    # ----------------------------------------------------------- dirigenti
    def ricevi_dirigenti(self, dati):
        for x in dati:
            try:
                self.in_attesa.append((x.symbol, x.time.date(), x.name or "", x.shares,
                                       x.price_per_share, self.codice(x), self.deposito(x)))
            except Exception as e:
                self.qualita[0]["errori"] += 1
                self.esempi.append(f"ERRORE {e}"[:150])
        return []

    @staticmethod
    def codice(x):
        """P acquisto, S vendita, A altro, None se non disponibile."""
        if x.time.date() < CODICI_DAL:
            return None
        c = int(x.transaction_code)
        return "P" if c == 2 else "S" if c == -1 else "A"

    @staticmethod
    def deposito(x):
        if x.time.date() < CODICI_DAL or x.file_date.year < 2000 or x.date.year < 2000:
            return None
        return x.date.date(), x.file_date.date()

    def leggi_dirigenti(self):
        """Riconosce acquisti e vendite sul mercato confrontando il prezzo con la chiusura."""
        righe, self.in_attesa = self.in_attesa, []
        for simbolo, giorno, nome, azioni, prezzo, codice, date in righe:
            q = self.qualita[giorno.year]
            q["righe"] += 1
            s = self.stati.get(simbolo)
            if s is None:
                continue
            q["note"] += 1
            self.titoli_righe[giorno.year].add(s.i)
            if not azioni or not prezzo or prezzo <= 0:
                q["senza"] += 1
                continue
            azioni, prezzo = float(azioni), float(prezzo)
            q["negative"] += azioni < 0
            g = bisect_right(self.calendario, giorno)       # giorno di borsa della riga
            scarti = [abs(prezzo / s.chiusure[g - k] - 1) if g - k in s.chiusure else 9.0
                      for k in range(6)]
            vicino = min(scarti) <= TOLLERANZA
            if azioni > 0:
                q["compra"] += 1
                q["compra vicino"] += vicino
            if vicino:
                era = "dopo" if codice else "prima"
                self.ritardi[era, "tot"] += 1
                for k in range(6):
                    self.ritardi[era, k] += scarti[k] <= 0.005
            if codice:
                q["P"] += codice == "P"
                q["P vicino"] += codice == "P" and vicino and azioni > 0
                q["codice " + ("+" if azioni > 0 else "-") + codice] += 1
            if date:
                q["date"] += 1
                q["riga=operazione"] += giorno == date[0]
                q["riga=deposito"] += giorno == date[1]
                q["deposito dopo riga"] += date[1] > giorno
                q["deposito>riga+2"] += (date[1] - giorno).days > 4
            if simbolo.value == "JPM" and "DIMON" in nome.upper() and azioni > 0 and vicino:
                self.esempi.append(f"JPM {giorno} {azioni:.0f}x{prezzo:.2f}")
            persona = " ".join(nome.upper().replace(".", "").replace(",", " ").split())
            if not vicino or not persona or ENTE.search(persona):
                continue
            if codice and codice != ("P" if azioni > 0 else "S"):
                continue
            if date and (date[1] - giorno).days > 4:    # comunicata in ritardo: non si usa
                continue
            riga = (g, persona, azioni, prezzo)
            if riga not in s.righe:
                s.righe.append(riga)

    def gruppo(self, s, ritardo=RITARDO, finestra=FINESTRA, verso=1):
        """(persone, dollari) che hanno operato nella finestra; 0 se non c'e' nulla di nuovo."""
        spesa, prezzi, nuova = defaultdict(float), set(), False
        for g, persona, azioni, prezzo in s.righe:
            eta = self.oggi - g
            if azioni * verso > 0 and ritardo <= eta < ritardo + finestra:
                spesa[persona] += abs(azioni) * prezzo
                prezzi.add(round(prezzo, 4))
                nuova = nuova or eta < ritardo + self.oggi - self.ultima_decisione
        n = sum(v >= VALORE_MIN for v in spesa.values())
        # tutti allo stesso prezzo: piano aziendale o collocamento, non scelte separate
        if not nuova or (n > 1 and len(prezzi) < 2):
            return 0, 0.0
        return n, sum(spesa.values())

    # ------------------------------------------------------------- segnali
    def cerca_gruppi(self, visti):
        segnali, comprati = [], []
        for s, _ in visti:
            if not s.righe:
                continue
            s.righe = [x for x in s.righe if self.oggi - x[0] < 70]
            if not self.idonei[s.i]:
                continue
            i = s.i
            n, dollari = self.gruppo(s)
            self.evento("D uno", i, n >= 1)
            self.evento("D tre", i, n >= 3)
            self.evento("D 10g", i, self.gruppo(s, finestra=10)[0] >= DIRIGENTI_MIN)
            self.evento("D 42g", i, self.gruppo(s, finestra=42)[0] >= DIRIGENTI_MIN)
            self.evento("D tardi", i, self.gruppo(s, ritardo=RITARDO + 5)[0] >= DIRIGENTI_MIN)
            self.evento("VENDITE", i, self.gruppo(s, verso=-1)[0] >= DIRIGENTI_MIN)
            if n < DIRIGENTI_MIN:
                continue
            self.evento("D BASE", i)
            self.evento("D dura63", i, durata=63)
            self.evento("D dura252", i, durata=252)
            self.evento("D liquide", i, s.scambi >= 5e6)
            self.evento("D " + ("piccole" if self.piccole[i] else "grandi"), i)
            comprati.append(s)
            if s.cap > 0:
                segnali.append((dollari / s.cap, s.symbol))
        self.scegli_gemelli(visti, comprati)
        self.ultima_decisione = self.oggi
        segnali.sort(key=lambda x: x[0], reverse=True)
        self.segnali = segnali

    def scegli_gemelli(self, visti, comprati):
        """Per ogni segnale, i titoli piu' simili per scambi e calo, senza acquisti recenti."""
        if not comprati:
            return
        tutti = [s for s, _ in visti if self.idonei[s.i]]
        n = len(tutti)
        posto = {s.i: k for k, s in enumerate(tutti)}
        def ordine(v):
            o = np.empty(n)
            o[np.argsort(v)] = np.arange(n) / n
            return o
        a = ordine(np.array([s.scambi for s in tutti]))
        b = ordine(np.array([s.ultimo / max(s.massimi) for s in tutti]))
        attivi = self.fine_evento["D uno"] >= self.oggi
        fuori = np.array([bool(attivi[s.i]) for s in tutti])
        for s in comprati:
            k = posto[s.i]
            d = (a - a[k]) ** 2 + (b - b[k]) ** 2
            d[fuori] = 9.0
            for j in np.argsort(d)[:GEMELLI]:
                if d[j] < 9.0:
                    self.evento("GEMELLI", tutti[j].i)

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
        if self.is_warming_up or PERIODO == "PROVA" or self.spy not in data.bars:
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
        self.rapporto_dati()
        if PERIODO == "PROVA":
            self.scrivi("FINE REPORT", riserva=0)
            return
        if self.crescita_paniere:
            self.chiudi_mese_panieri()
        finale = self.portfolio.total_portfolio_value
        caso = np.sort(self.caso_cassa + self.caso_valore.sum(axis=1))
        batte = float((caso < finale).mean())
        self.scrivi(f"REPORT DIRIGENTI v1 {PERIODO} {COSTI}")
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
        self.scrivi(f"DATI nonUSA{len(self.esclusi)} universo{int(np.mean(self.conta_universo or [0]))} "
                    f"anomalie{self.anomalie} confermati{self.confermati}")
        base = "D BASE"
        for nome in sorted(self.mesi_panieri):
            righe = self.mesi_panieri[nome]
            m, t, netto, t_netto = self.sintesi(nome, righe)
            self.scrivi(f"P {nome} ev{self.eventi[nome]} n{np.mean(self.titoli_paniere[nome]):.0f} "
                        f"ex{m:.1f}%/a t{t:.1f} netto{netto:.1f} t{t_netto:.1f}")
            if nome == base:
                self.set_summary_statistic("Extra netto annuo", f"{netto:.1f}%")
                self.set_summary_statistic("t dell'extra netto (serve > 2, poi conferma)", f"{t_netto:.2f}")
        # I dirigenti aggiungono qualcosa rispetto a titoli simili?
        righe, altri = self.mesi_panieri.get(base, []), self.mesi_panieri.get("GEMELLI", [])
        diff = {m: r for m, r, _ in altri}
        diff = [(m, r - diff[m]) for m, r, _ in righe if m in diff]
        for da, a in ((2014, 2026), (2014, 2017), (2018, 2021), (2022, 2024), (2025, 2026)):
            v = [x for m, x in diff if da <= m[0] <= a]
            if len(v) >= 12:
                m, t = media_t(v)
                self.scrivi(f"X BASE-GEMELLI {da}-{a} {m * 1200:.1f}%/a t{t:.2f}")
        for nome in (base, "GEMELLI", "D tardi", "VENDITE"):
            for da, a in ((2014, 2017), (2018, 2021), (2022, 2024), (2025, 2026)):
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

    def rapporto_dati(self):
        """Solo qualita' dei dati: nessun rendimento."""
        self.scrivi(f"REPORT DIRIGENTI v1 {PERIODO} DATI titoli{len(self.stati)} "
                    f"errori{self.qualita.pop(0, {}).get('errori', 0)}")
        morto = {s.i for s in self.per_indice if self.oggi - s.giorno > 10}
        for anno in sorted(self.qualita):
            q = self.qualita[anno]
            vivi, morti = self.titoli_anno[anno] - morto, self.titoli_anno[anno] & morto
            con = self.titoli_righe[anno]
            pc = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
            self.scrivi(f"A {anno} righe{q['righe']} note{q['note']} senza{pc(q['senza'], q['note'])} "
                        f"neg{pc(q['negative'], q['note'] - q['senza'])} compra{q['compra']} "
                        f"vicino{pc(q['compra vicino'], q['compra'])} "
                        f"copreVivi{pc(len(con & vivi), len(vivi))}/{len(vivi)} "
                        f"copreSpariti{pc(len(con & morti), len(morti))}/{len(morti)}")
            if q["date"] or q["codice +P"]:
                self.scrivi(f"C {anno} " + " ".join(f"{k}:{q[k]}" for k in (
                    "codice +P", "codice +S", "codice +A", "codice -P", "codice -S", "codice -A",
                    "P", "P vicino", "date", "riga=operazione", "riga=deposito",
                    "deposito dopo riga", "deposito>riga+2")))
        for era in ("prima", "dopo"):
            n = self.ritardi[era, "tot"]
            if n:
                self.scrivi(f"G {era} n{n} prezzo uguale alla chiusura di k giorni prima: "
                            + " ".join(f"{k}={100 * self.ritardi[era, k] / n:.1f}%" for k in range(6)))
        for e in self.esempi[:6]:
            self.scrivi("E " + e)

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
