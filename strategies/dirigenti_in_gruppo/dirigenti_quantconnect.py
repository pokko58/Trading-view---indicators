# region imports
from AlgorithmImports import *
import math
from bisect import bisect_right
import numpy as np
from collections import defaultdict
# endregion

# =====================================================================
#  STRATEGIA DIRIGENTI CHE COMPRANO IN GRUPPO (azioni USA, solo test, mai ordini reali)
#  Le uniche righe da cambiare tra un test e l'altro sono queste 2.
# =====================================================================
PERIODO = "IN_SAMPLE"      # "PROVA" (2012, solo controllo dei dati: nessun acquisto o rendimento)
                           # "IN_SAMPLE" (luglio 2006 - 2019)
                           # "OUT_OF_SAMPLE" (2020 - settembre 2026): UNA volta sola, alla fine
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

DATE = {"PROVA": ((2012, 1, 3), (2012, 12, 31)),
        "IN_SAMPLE": ((2006, 7, 3), (2019, 12, 31)),
        "OUT_OF_SAMPLE": ((2020, 1, 2), (2026, 9, 30))}
# Acquisti dei dirigenti: dati ufficiali e gratuiti della SEC, ridotti a un file per anno.
# Riga: data di deposito, titolo, persona, giorni tra acquisto e deposito, dollari, prezzo
DATI = ("https://raw.githubusercontent.com/pokko58/Trading-view---indicators/decb78e5ef098c21f4e6a024872919d45e647de8"
        "/strategies/dirigenti_in_gruppo/dati_sec/{}.csv")
MOLTIPLICA_COSTI = {"OTTIMISTICO": 0.5, "BASE": 1.0, "STRESS": 2.0}[COSTI]

# Regole fissate il 30/12/2026, prima di qualsiasi risultato
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
FINESTRA = 21              # acquisti dell'ultimo mese di borsa
DIRIGENTI_MIN = 2          # persone diverse che comprano
VALORE_MIN = 10_000        # dollari spesi da ognuna
TOLLERANZA = 0.10          # prezzo pagato vicino a quello di mercato, altrimenti si scarta
GEMELLI = 5                # titoli simili senza acquisti, per ogni segnale
DURATA = 126               # giorni di borsa in posizione (circa 6 mesi)
STOP = 0.30                # uscita se la chiusura e' il 30% sotto l'ingresso
MAX_POSIZIONI = 20
SALTO = (-0.75, 3.0)       # movimenti di un giorno oltre questi limiti vanno confermati
PICCOLA = 2_000_000_000    # sotto questa capitalizzazione e' una societa' piccola
N_CASO = 200               # portafogli casuali di confronto
MAX_TITOLI = 40000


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
        self.righe = []         # acquisti dei dirigenti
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
        self.ultima_decisione = 0
        self.conta_universo = []
        self.anomalie = 0                       # salti non confermati il giorno dopo: scartati
        self.confermati = 0                     # salti confermati: tenuti
        self.qualita = defaultdict(lambda: defaultdict(int))    # anno -> conteggi
        self.titoli_anno = defaultdict(set)
        self.titoli_righe = defaultdict(set)
        self.nomi_visti = set()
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
        self.scarica(max(2006, inizio[0] - 1), fine[0])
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

        self.leggi_dirigenti(visti)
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
    def scarica(self, da, a):
        self.sec, self.prossima = [], 0
        for anno in range(da, a + 1):
            testo = self.download(DATI.format(anno)) or ""
            prima = len(self.sec)
            for riga in testo.splitlines():
                c = riga.split(",")
                if len(c) == 6 and c[0].isdigit():
                    self.sec.append((datetime.strptime(c[0], "%Y%m%d").date(), c[1], c[2],
                                     int(c[3]), float(c[4]), float(c[5])))
            if len(self.sec) - prima < 100:
                raise ValueError(f"DATI SEC {anno} NON SCARICATI ({len(testo)} caratteri)")
        self.sec.sort(key=lambda x: x[0])

    def leggi_dirigenti(self, visti):
        """Usa solo gli acquisti gia' depositati alla SEC entro il giorno dei prezzi."""
        ieri, nuove = self.calendario[-1], []
        while self.prossima < len(self.sec) and self.sec[self.prossima][0] <= ieri:
            nuove.append(self.sec[self.prossima])
            self.prossima += 1
        if PERIODO == "PROVA":
            self.nomi_visti.update(s.symbol.value for s, _ in visti)
        if not nuove:
            return
        # il titolo si riconosce dal nome che aveva quel giorno
        nomi = {"".join(c for c in f.symbol.value if c.isalnum()): s for s, f in visti}
        for deposito, nome, persona, indietro, dollari, prezzo in nuove:
            q = self.qualita[deposito.year]
            q["righe"] += 1
            s = nomi.get(nome)
            if s is None:
                continue
            q["note"] += 1
            # il prezzo dichiarato deve somigliare alla chiusura di quel giorno
            g = bisect_right(self.calendario, deposito - timedelta(days=indietro))
            vicini = [s.chiusure[k] for k in (g - 1, g) if k in s.chiusure]
            if not vicini:
                q["vecchie"] += 1
                continue
            if min(abs(prezzo / v - 1) for v in vicini) > TOLLERANZA:
                q["prezzo diverso"] += 1
                continue
            q["buone"] += 1
            self.titoli_righe[deposito.year].add(s.i)
            if nome == "JPM" and dollari > 1e6:
                self.esempi.append(f"JPM {deposito} {dollari:.0f}$ a {prezzo:.2f}")
            s.righe.append((self.oggi, persona, dollari, prezzo))

    def gruppo(self, s, ritardo=0, finestra=FINESTRA):
        """(persone, dollari) che hanno comprato nella finestra; 0 se non c'e' nulla di nuovo."""
        spesa, prezzi, nuova = defaultdict(float), set(), False
        for g, persona, dollari, prezzo in s.righe:
            eta = self.oggi - g
            if ritardo <= eta < ritardo + finestra:
                spesa[persona] += dollari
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
            self.evento("D tardi", i, self.gruppo(s, ritardo=5)[0] >= DIRIGENTI_MIN)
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
        self.scrivi(f"REPORT DIRIGENTI v2 {PERIODO} {COSTI}")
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
                self.set_summary_statistic("t dell'extra netto (serve > 3)", f"{t_netto:.2f}")
        # I dirigenti aggiungono qualcosa rispetto a titoli simili?
        righe, altri = self.mesi_panieri.get(base, []), self.mesi_panieri.get("GEMELLI", [])
        diff = {m: r for m, r, _ in altri}
        diff = [(m, r - diff[m]) for m, r, _ in righe if m in diff]
        for da, a in ((2006, 2026), (2006, 2012), (2013, 2019), (2020, 2022), (2023, 2026)):
            v = [x for m, x in diff if da <= m[0] <= a]
            if len(v) >= 12:
                m, t = media_t(v)
                self.scrivi(f"X BASE-GEMELLI {da}-{a} {m * 1200:.1f}%/a t{t:.2f}")
        for nome in (base, "GEMELLI", "D tardi"):
            for da, a in ((2006, 2012), (2013, 2019), (2020, 2022), (2023, 2026)):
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
        self.scrivi(f"REPORT DIRIGENTI v2 {PERIODO} DATI titoli{len(self.stati)} sec{len(self.sec)}")
        fine = {s.i: self.calendario[s.giorno - 1] for s in self.per_indice
                if self.oggi - s.giorno > 10}
        for anno in sorted(self.qualita):
            q = self.qualita[anno]
            # spariti: solo dopo almeno un altro anno intero. Chi sta per essere comprato
            # tratta in segreto e per legge i suoi dirigenti non comprano: non e' un dato mancante
            vivi = {i for i in self.titoli_anno[anno] if i not in fine}
            morti = {i for i in self.titoli_anno[anno] if i in fine and fine[i].year > anno + 1}
            con = self.titoli_righe[anno]
            pc = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
            self.scrivi(f"A {anno} note{q['note']} buone{q['buone']} "
                        f"prezzo diverso{q['prezzo diverso']} vivi{pc(len(con & vivi), len(vivi))}"
                        f"/{len(vivi)} spariti{pc(len(con & morti), len(morti))}/{len(morti)}")
        if PERIODO == "PROVA":
            coppie = (("PCLN", "BKNG"), ("COH", "TPR"), ("UTX", "RTX"), ("FB", "META"))
            self.scrivi("NOMI " + " ".join(f"{a}:{a in self.nomi_visti}/{b}:{b in self.nomi_visti}"
                                           for a, b in coppie))
            buone = sum(q["buone"] for q in self.qualita.values())
            self.scrivi(f"ESITO: {'DATI ARRIVATI' if buone > 1000 else 'DATI INSUFFICIENTI'}, "
                        f"{buone} acquisti riconosciuti")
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
