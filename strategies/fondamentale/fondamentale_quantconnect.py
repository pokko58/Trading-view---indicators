# region imports
from AlgorithmImports import *
import math
from collections import defaultdict
# endregion

# =====================================================================
#  STRATEGIA FONDAMENTALE + VALUTAZIONE + CONFERMA TECNICA  (solo test)
#  Le uniche righe da cambiare tra un test e l'altro sono queste 5.
# =====================================================================
PERIODO = "IN_SAMPLE"      # "IN_SAMPLE" (2004-2019) oppure "OUT_OF_SAMPLE" (2020-2026)
VARIANTE = "A"             # A = solo valore | B = prezzo > media 200 | C = RSI < 35
                           # D = incrocio sopra media 50 | M = RSI < 45 + incrocio MACD
FAIR_VALUE = "COMPOSITO"   # "COMPOSITO" | "DCF" | "STORICO" | "PEER"
RISCHIO = 0.01             # capitale rischiato per operazione (0.01 = 1%)
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

DATE = {"IN_SAMPLE": ((2004, 1, 1), (2019, 12, 31)),
        "OUT_OF_SAMPLE": ((2020, 1, 1), (2026, 11, 30))}
SLIPPAGE = {"OTTIMISTICO": 0.0002, "BASE": 0.001, "STRESS": 0.003}

# Soglie della strategia: (originale, permissiva, restrittiva)
SOGLIE = {
    "roic": (0.15, 0.12, 0.18),       # maggiore di
    "crescita": (0.08, 0.05, 0.10),   # maggiore di
    "margine": (0.10, 0.08, 0.15),    # maggiore di
    "debito": (2.0, 3.0, 1.0),        # minore di
    "pe": (20.0, 25.0, 15.0),         # minore di
    "fcfy": (0.05, 0.03, 0.07),       # maggiore di
}
MINORE_DI = ("debito", "pe")
SCONTO = 0.25              # margine di sicurezza minimo
MAX_POSIZIONI = 10
MAX_PER_SETTORE = 4
MAX_POTENZIALE = 0.60      # tetto al guadagno atteso: lo stop non supera mai il -20%
MAX_GIORNI = 365           # durata massima di un'operazione
PAUSA_DOPO_STOP = 90       # giorni prima di poter ricomprare un titolo uscito in stop

# DCF semplificato a due stadi sul flusso di cassa libero
TASSO = 0.09
CRESCITA_FINALE = 0.025
CRESCITA_MAX = 0.15


def valido(x):
    return x is not None and math.isfinite(x)


def mediana(valori):
    v = sorted(valori)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def media_t(valori):
    """Media e statistica t (quante volte la media supera il suo errore)."""
    n = len(valori)
    if n < 3:
        return 0.0, 0.0
    m = sum(valori) / n
    var = sum((x - m) ** 2 for x in valori) / (n - 1)
    return m, (m / math.sqrt(var / n) if var > 0 else 0.0)


def regressione(y, x):
    """Alpha mensile, beta e t dell'alpha di y rispetto a x."""
    n = len(y)
    if n < 12:
        return 0.0, 0.0, 0.0
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        return my, 0.0, 0.0
    beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    alpha = my - beta * mx
    s2 = sum((b - alpha - beta * a) ** 2 for a, b in zip(x, y)) / (n - 2)
    se = math.sqrt(s2 * (1 / n + mx * mx / sxx))
    return alpha, beta, (alpha / se if se > 0 else 0.0)


def fattore_dcf(crescita):
    """Valore attuale dei flussi futuri per ogni euro di FCF di oggi."""
    g0 = min(max(crescita, 0.0), CRESCITA_MAX)
    flusso, valore = 1.0, 0.0
    for anno in range(1, 11):
        g = g0 + (CRESCITA_FINALE - g0) * (anno - 1) / 9
        flusso *= 1 + g
        valore += flusso / (1 + TASSO) ** anno
    finale = flusso * (1 + CRESCITA_FINALE) / (TASSO - CRESCITA_FINALE)
    return valore + finale / (1 + TASSO) ** 10


class Scheda:
    """Fotografia mensile dei dati di una societa'."""
    __slots__ = ("symbol", "prezzo", "settore", "gruppo", "cap", "roic", "crescita",
                 "margine", "debito", "pe", "fcfy", "netto", "ev_ebit",
                 "pe5", "pfcf5", "ev_ebit5", "potenziale")


class Titolo:
    """Indicatori giornalieri di un titolo osservato."""

    def __init__(self):
        self.sma50 = SimpleMovingAverage(50)
        self.sma200 = SimpleMovingAverage(200)
        self.rsi = RelativeStrengthIndex(14)
        self.macd = MovingAverageConvergenceDivergence(12, 26, 9)
        self.close = 0.0
        self.fair_value = None      # nella stessa scala dei prezzi rettificati
        self.incrocio50 = False
        self.incrocio_macd = False

    def aggiorna(self, tempo, close):
        sotto50 = self.sma50.is_ready and self.close <= self.sma50.current.value
        sotto_macd = (self.macd.is_ready and
                      self.macd.current.value <= self.macd.signal.current.value)
        for ind in (self.sma50, self.sma200, self.rsi, self.macd):
            ind.update(tempo, close)
        self.close = close
        self.incrocio50 = sotto50 and close > self.sma50.current.value
        self.incrocio_macd = (sotto_macd and
                              self.macd.current.value > self.macd.signal.current.value)

    def segnale(self):
        if VARIANTE == "A":
            return True
        if VARIANTE == "B":
            return self.sma200.is_ready and self.close > self.sma200.current.value
        if VARIANTE == "C":
            return self.rsi.is_ready and self.rsi.current.value < 35
        if VARIANTE == "D":
            return self.incrocio50
        return (self.rsi.is_ready and self.rsi.current.value < 45
                and self.incrocio_macd)


class Posizione:
    def __init__(self, settore, stop, target):
        self.settore = settore
        self.stop = stop
        self.target = target
        self.entrata = None
        self.data = None
        self.spy = None
        self.uscita = None          # motivo dell'uscita, quando l'ordine e' partito


class StrategiaFondamentale(QCAlgorithm):

    def initialize(self):
        if VARIANTE not in ("A", "B", "C", "D", "M"):
            raise ValueError("VARIANTE deve essere A, B, C, D oppure M")
        if FAIR_VALUE not in ("COMPOSITO", "DCF", "STORICO", "PEER"):
            raise ValueError("FAIR_VALUE non valido")
        inizio, fine = DATE[PERIODO]
        self.set_start_date(*inizio)
        self.set_end_date(*fine)
        self.set_cash(10000)
        self.set_brokerage_model(BrokerageName.INTERACTIVE_BROKERS_BROKERAGE,
                                 AccountType.MARGIN)
        self.add_security_initializer(
            lambda s: s.set_slippage_model(ConstantSlippageModel(SLIPPAGE[COSTI])))
        self.settings.free_portfolio_value_percentage = 0.02

        self.spy = self.add_equity("SPY", Resolution.DAILY, leverage=1).symbol
        self.set_benchmark(self.spy)

        self.titoli = {}            # symbol -> Titolo
        self.candidati = {}         # symbol -> Scheda (filtri e sconto superati)
        self.schede_detenute = {}   # symbol -> Scheda dei titoli in portafoglio
        self.posizioni = {}         # symbol -> Posizione
        self.pausa = {}             # symbol -> data da cui si puo' ricomprare
        self.operazioni = []        # (rendimento, extra su SPY, motivo)
        self.mesi = []              # (rendimento strategia, rendimento SPY, tasso)
        self.ultimo_mese = None     # (capitale, prezzo SPY)
        self.esposizione = []
        self.panieri = defaultdict(list)     # nome -> [(rend., universo, n)]
        self.panieri_attivi = None
        self.diagnosi = []
        self.scomparsi = 0
        self.nuova_selezione = False
        self.ordini_rifiutati = 0

        self.universe_settings.resolution = Resolution.DAILY
        self.universe_settings.leverage = 1
        self.universe_settings.schedule.on(self.date_rules.month_start(self.spy))
        self.add_universe(self.seleziona)

    # ----------------------------------------------------------------- dati
    def leggi(self, f):
        """Legge i fondamentali. None se manca anche un solo dato necessario."""
        v, o = f.valuation_ratios, f.operation_ratios
        s = Scheda()
        s.symbol, s.cap = f.symbol, float(f.market_cap)
        s.prezzo = f.price * f.price_factor * f.split_factor
        s.potenziale = None
        s.roic = o.roic.one_year
        s.crescita = o.revenue_growth.five_years
        s.margine = o.fcf_sales_ratio.one_year
        s.fcfy = v.fcf_yield
        if not all(valido(x) for x in (s.roic, s.crescita, s.margine, s.fcfy)):
            return None
        bilancio = f.financial_statements.balance_sheet
        ebitda = f.financial_statements.income_statement.ebitda.twelve_months
        cassa = bilancio.cash_and_cash_equivalents.value
        debito = bilancio.total_debt.value
        if not (valido(ebitda) and valido(cassa)):
            return None
        s.netto = (debito if valido(debito) else 0.0) - cassa
        # EBITDA negativo: il rapporto non ha senso, il filtro non e' superato
        s.debito = s.netto / ebitda if ebitda > 0 else 999.0
        # P/E mancante = utili negativi: il filtro non e' superato
        s.pe = v.pe_ratio if valido(v.pe_ratio) and v.pe_ratio > 0 else 9999.0
        s.ev_ebit = v.ev_to_ebit
        s.pe5, s.pfcf5, s.ev_ebit5 = (v.pe_ratio_5_year_average,
                                      v.fcf_ratio_5_yr_avg, v.ev_to_ebit_5_yr_avg)
        a = f.asset_classification
        s.settore, s.gruppo = a.morningstar_sector_code, a.morningstar_industry_group_code
        return s

    @staticmethod
    def supera(s, livelli=None):
        """True se la scheda supera i sei filtri. livelli: {filtro: 0|1|2}."""
        for nome, soglie in SOGLIE.items():
            soglia = soglie[livelli.get(nome, 0) if livelli else 0]
            x = getattr(s, nome)
            if not (x < soglia if nome in MINORE_DI else x > soglia):
                return False
        return True

    @staticmethod
    def da_multipli(s, pe_rif, pfcf_rif, ev_rif):
        """Rapporto fair value / prezzo dato dai multipli di riferimento."""
        r = []
        if valido(pe_rif) and pe_rif > 0 and s.pe < 9999:
            r.append(pe_rif / s.pe)
        if valido(pfcf_rif) and pfcf_rif > 0 and s.fcfy > 0:
            r.append(pfcf_rif * s.fcfy)
        if valido(ev_rif) and ev_rif > 0 and valido(s.ev_ebit) and s.ev_ebit > 0:
            # l'EV comprende il debito: si torna al valore delle azioni
            r.append(((s.cap + s.netto) * ev_rif / s.ev_ebit - s.netto) / s.cap)
        if len(r) < 2:
            return None
        return min(max(mediana(r), 0.0), 3.0)

    def calcola_fair_value(self, s, multipli_peer):
        dcf = min(max(s.fcfy * fattore_dcf(s.crescita), 0.0), 3.0)
        storico = self.da_multipli(s, s.pe5, s.pfcf5, s.ev_ebit5)
        rif = multipli_peer.get(("g", s.gruppo)) or multipli_peer.get(("s", s.settore))
        peer = self.da_multipli(s, *rif) if rif else None
        parti = {"DCF": [(1.0, dcf)], "STORICO": [(1.0, storico)], "PEER": [(1.0, peer)],
                 "COMPOSITO": [(0.4, dcf), (0.3, storico), (0.3, peer)]}[FAIR_VALUE]
        if any(x is None for _, x in parti):
            return None
        return sum(peso * x for peso, x in parti)

    @staticmethod
    def multipli_peer(schede):
        """Mediane di P/E, P/FCF ed EV/EBIT per gruppo industriale e settore."""
        gruppi = defaultdict(list)
        for s in schede:
            gruppi[("g", s.gruppo)].append(s)
            gruppi[("s", s.settore)].append(s)
        esito = {}
        for chiave, lista in gruppi.items():
            if len(lista) < 10:
                continue
            serie = ([s.pe for s in lista if s.pe < 9999],
                     [1 / s.fcfy for s in lista if s.fcfy > 0],
                     [s.ev_ebit for s in lista if valido(s.ev_ebit) and s.ev_ebit > 0])
            esito[chiave] = tuple(mediana(x) if len(x) >= 5 else None for x in serie)
        return esito

    # ----------------------------------------------- selezione, una volta al mese
    def seleziona(self, fondamentali):
        schede, liquidi = {}, 0
        for f in fondamentali:
            if (f.price < 5 or f.dollar_volume < 5_000_000
                    or not f.has_fundamental_data or f.market_cap < 1_000_000_000):
                # chi e' in portafoglio si continua a seguire comunque
                if f.symbol not in self.posizioni or not f.has_fundamental_data:
                    continue
            settore = f.asset_classification.morningstar_sector_code
            if settore in (0, MorningstarSectorCode.FINANCIAL_SERVICES,
                           MorningstarSectorCode.REAL_ESTATE):
                continue            # banche e immobiliari richiedono altre metriche
            liquidi += 1
            s = self.leggi(f)
            if s is not None:
                schede[f.symbol] = s

        lista = list(schede.values())
        peer = self.multipli_peer(lista)
        for s in lista:
            rapporto = self.calcola_fair_value(s, peer)
            s.potenziale = rapporto - 1 if rapporto is not None else None

        minimo = 1 / (1 - SCONTO) - 1        # sconto 25% = potenziale +33,3%
        passano = [s for s in lista if self.supera(s)]
        scontati = [s for s in passano
                    if s.potenziale is not None and s.potenziale >= minimo]
        self.candidati = {s.symbol: s for s in scontati}
        self.schede_detenute = {k: schede[k] for k in self.posizioni if k in schede}
        self.nuova_selezione = True
        self.aggiorna_panieri(fondamentali, lista, passano, scontati, minimo)
        self.annota_diagnosi(liquidi, lista, passano, scontati)
        return list(set(self.candidati) | set(self.posizioni))

    def aggiorna_panieri(self, fondamentali, lista, passano, scontati, minimo):
        """Panieri equipesati senza costi: mostrano quale regola aggiunge valore."""
        if self.panieri_attivi:
            prezzi = {f.symbol: f.price * f.price_factor * f.split_factor
                      for f in fondamentali}
            rend = {}
            for simbolo, p0 in self.panieri_attivi["UNIVERSO"].items():
                p1 = prezzi.get(simbolo)
                if p1 is None or p1 <= 0:
                    self.scomparsi += 1      # delistato: rendimento ignoto, si usa 0
                    rend[simbolo] = 0.0
                else:
                    rend[simbolo] = min(p1 / p0 - 1, 2.0)
            base = sum(rend.values()) / len(rend)
            for nome, membri in self.panieri_attivi.items():
                r = sum(rend[k] for k in membri) / len(membri) if membri else base
                self.panieri[nome].append((r, base, len(membri)))

        validi = [s for s in lista if s.prezzo > 0]
        if not validi:
            self.panieri_attivi = None
            return
        tec = MorningstarSectorCode.TECHNOLOGY
        nuovi = {"UNIVERSO": validi, "FILTRI": passano, "FILTRI+SCONTO": scontati,
                 "SCONTO": [s for s in lista
                            if s.potenziale is not None and s.potenziale >= minimo],
                 "F+S TECNO": [s for s in scontati if s.settore == tec],
                 "F+S ALTRI": [s for s in scontati if s.settore != tec]}
        for nome in SOGLIE:
            nuovi["solo " + nome] = [s for s in lista if self.supera_uno(s, nome)]
            nuovi[nome + " largo"] = [s for s in lista if self.supera(s, {nome: 1})]
            nuovi[nome + " stretto"] = [s for s in lista if self.supera(s, {nome: 2})]
        self.panieri_attivi = {k: {s.symbol: s.prezzo for s in v if s.prezzo > 0}
                               for k, v in nuovi.items()}

    @staticmethod
    def supera_uno(s, nome):
        x, soglia = getattr(s, nome), SOGLIE[nome][0]
        return x < soglia if nome in MINORE_DI else x > soglia

    def annota_diagnosi(self, liquidi, lista, passano, scontati):
        if self.time.month != 1 or not lista:
            return
        med = [mediana([getattr(s, k) for s in lista])
               for k in ("roic", "crescita", "margine", "debito", "pe", "fcfy")]
        con_fv = sum(1 for s in lista if s.potenziale is not None)
        self.diagnosi.append(
            f"{self.time.year} liq{liquidi} dati{len(lista)} fv{con_fv} "
            f"filtri{len(passano)} sconto{len(scontati)} med "
            + "/".join(f"{x:.3g}" for x in med))

    # --------------------------------------------------------- indicatori
    def on_securities_changed(self, changes):
        for sec in changes.removed_securities:
            if sec.symbol not in self.posizioni:
                self.titoli.pop(sec.symbol, None)
        for sec in changes.added_securities:
            simbolo = sec.symbol
            if simbolo == self.spy or simbolo in self.titoli:
                continue
            t = Titolo()
            for barra in self.history[TradeBar](simbolo, 260, Resolution.DAILY):
                t.aggiorna(barra.end_time, barra.close)
            self.titoli[simbolo] = t

    def fissa_fair_value(self):
        """Fair value in prezzo, sull'ultima chiusura nota al momento della selezione."""
        self.nuova_selezione = False
        for simbolo, t in self.titoli.items():
            s = self.candidati.get(simbolo) or self.schede_detenute.get(simbolo)
            if s and s.potenziale is not None and t.close > 0:
                t.fair_value = t.close * (1 + s.potenziale)

    # ---------------------------------------------------- decisioni a fine giornata
    def on_data(self, data):
        if self.spy not in data.bars:
            return
        if self.nuova_selezione:
            self.fissa_fair_value()
        for simbolo, t in self.titoli.items():
            if simbolo in data.bars:
                t.aggiorna(data.bars[simbolo].end_time, data.bars[simbolo].close)
        self.fine_mese()
        self.controlla_uscite(data)
        self.controlla_entrate(data)
        capitale = self.portfolio.total_portfolio_value
        self.esposizione.append(self.portfolio.total_holdings_value / capitale)

    def fine_mese(self):
        """Il primo giorno di borsa del mese chiude il mese precedente."""
        spy = self.securities[self.spy].price
        ora = (self.time.year, self.time.month)
        capitale = self.portfolio.total_portfolio_value
        if self.ultimo_mese is None:
            self.ultimo_mese = (ora, capitale, spy)
        elif ora != self.ultimo_mese[0]:
            tasso = self.risk_free_interest_rate_model.get_interest_rate(self.time) / 12
            self.mesi.append((capitale / self.ultimo_mese[1] - 1,
                              spy / self.ultimo_mese[2] - 1, tasso))
            self.ultimo_mese = (ora, capitale, spy)
            self.rivedi_tesi()

    def rivedi_tesi(self):
        """Una volta al mese: tesi ancora valida? Il target segue il fair value."""
        for simbolo, p in list(self.posizioni.items()):
            s, t = self.schede_detenute.get(simbolo), self.titoli.get(simbolo)
            if s is None or t is None or p.entrata is None or p.uscita:
                continue
            if (s.roic < 0.10 or s.margine < 0.05 or s.debito > 3
                    or s.crescita < 0.04):
                self.esci(simbolo, p, "F")
            elif t.fair_value:
                p.target = min(t.fair_value, t.close * (1 + MAX_POTENZIALE))

    def controlla_uscite(self, data):
        for simbolo, p in list(self.posizioni.items()):
            if p.entrata is None or p.uscita or simbolo not in data.bars:
                continue
            close = data.bars[simbolo].close
            if close <= p.stop:
                self.esci(simbolo, p, "S")
            elif close >= p.target:
                self.esci(simbolo, p, "T")
            elif (self.time - p.data).days >= MAX_GIORNI:
                self.esci(simbolo, p, "D")

    def esci(self, simbolo, p, motivo):
        p.uscita = motivo
        self.market_on_open_order(simbolo, -self.portfolio[simbolo].quantity, tag=motivo)

    def controlla_entrate(self, data):
        posti = MAX_POSIZIONI - len(self.posizioni)
        if posti <= 0:
            return
        settori = defaultdict(int)
        for p in self.posizioni.values():
            settori[p.settore] += 1
        capitale = self.portfolio.total_portfolio_value
        disponibile = 0.97 * capitale - self.portfolio.total_holdings_value
        disponibile -= sum(self.impegnato(k) for k, p in self.posizioni.items()
                           if p.entrata is None)
        pronti = []
        for simbolo, s in self.candidati.items():
            t = self.titoli.get(simbolo)
            if (t is None or t.fair_value is None or simbolo in self.posizioni
                    or simbolo not in data.bars
                    or self.time < self.pausa.get(simbolo, self.time)):
                continue
            if t.close <= (1 - SCONTO) * t.fair_value and t.segnale():
                pronti.append((t.fair_value / t.close - 1, simbolo, s, t))
        pronti.sort(key=lambda x: x[0], reverse=True)
        for potenziale, simbolo, s, t in pronti:
            if posti <= 0:
                break
            if settori[s.settore] >= MAX_PER_SETTORE:
                continue
            guadagno = min(potenziale, MAX_POTENZIALE)
            perdita = guadagno / 3
            quota = min(RISCHIO / perdita, 1 / MAX_POSIZIONI if RISCHIO <= 0.02 else 1.0)
            importo = min(quota * capitale, disponibile)
            quantita = int(importo / t.close)
            if quantita < 1 or importo < 0.02 * capitale:
                continue
            self.posizioni[simbolo] = Posizione(s.settore, t.close * (1 - perdita),
                                                t.close * (1 + guadagno))
            self.market_on_open_order(simbolo, quantita)
            disponibile -= quantita * t.close
            settori[s.settore] += 1
            posti -= 1

    def impegnato(self, simbolo):
        return sum(o.quantity * self.titoli[simbolo].close
                   for o in self.transactions.get_open_orders(simbolo) if o.quantity > 0)

    def on_order_event(self, evento):
        p = self.posizioni.get(evento.symbol)
        if p is None:
            return
        if evento.status in (OrderStatus.INVALID, OrderStatus.CANCELED):
            self.ordini_rifiutati += 1
            if p.entrata is None:
                del self.posizioni[evento.symbol]
            else:
                p.uscita = None     # si riprova il giorno dopo
        elif evento.status == OrderStatus.FILLED:
            spy = self.securities[self.spy]
            if evento.fill_quantity > 0:
                p.entrata, p.data, p.spy = evento.fill_price, self.time, spy.open
            elif p.entrata:
                r = evento.fill_price / p.entrata - 1
                motivo = p.uscita or "L"        # L = titolo delistato
                self.operazioni.append((r, r - (spy.open / p.spy - 1), motivo,
                                        (self.time - p.data).days))
                if motivo == "S":
                    self.pausa[evento.symbol] = self.time + timedelta(PAUSA_DOPO_STOP)
                del self.posizioni[evento.symbol]

    # ---------------------------------------------------------------- rapporto
    def on_end_of_algorithm(self):
        self.usati = 0
        self.scrivi(f"REPORT v1 {PERIODO} {VARIANTE} {FAIR_VALUE} r{RISCHIO} {COSTI}")
        y = [a - c for a, _, c in self.mesi]
        x = [b - c for _, b, c in self.mesi]
        alpha, beta, t_alpha = regressione(y, x)
        rr = [o[0] for o in self.operazioni]
        vinte = [r for r in rr if r > 0]
        perse = [r for r in rr if r <= 0]
        extra, t_extra = media_t([o[1] for o in self.operazioni])
        espo = sum(self.esposizione) / max(len(self.esposizione), 1)
        finale = self.portfolio.total_portfolio_value
        self.scrivi(
            f"FINE cap{finale:.0f} mesi{len(self.mesi)} alpha{alpha * 1200:.2f}%/a "
            f"t{t_alpha:.2f} beta{beta:.2f} espo{espo:.2f} "
            f"costi{self.portfolio.total_fees:.0f} rifiutati{self.ordini_rifiutati}")
        self.scrivi(
            f"OPER n{len(rr)} vinte{len(vinte)} "
            f"mediaV{100 * sum(vinte) / max(len(vinte), 1):.1f} "
            f"mediaP{100 * sum(perse) / max(len(perse), 1):.1f} "
            f"extraSPY{100 * extra:.2f}% t{t_extra:.2f}")
        self.set_summary_statistic("Alpha annuo vs SPY", f"{alpha * 1200:.2f}%")
        self.set_summary_statistic("t dell'alpha (serve > 2)", f"{t_alpha:.2f}")
        self.set_summary_statistic("Operazioni chiuse", str(len(rr)))
        self.set_summary_statistic("Esposizione media", f"{espo:.0%}")
        for riga in self.diagnosi:
            self.scrivi("D " + riga)
        for nome, righe in self.panieri.items():
            crescita = 1.0
            for r, _, _ in righe:
                crescita *= 1 + r
            annuo = crescita ** (12 / len(righe)) - 1
            m, t = media_t([r - b for r, b, _ in righe])
            n = sum(k for _, _, k in righe) / len(righe)
            self.scrivi(f"P {nome} n{n:.0f} {annuo * 100:.1f}%/a "
                        f"ex{m * 1200:.1f} t{t:.1f}")
        self.scrivi(f"scomparsi{self.scomparsi}")
        self.blocchi("M ", [f"{a * 1000:.0f}/{b * 1000:.0f}" for a, b, _ in self.mesi])
        self.blocchi("T ", [f"{r * 1000:.0f}{m}{g}" for r, _, m, g in self.operazioni])
        self.scrivi("FINE REPORT", riserva=0)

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
