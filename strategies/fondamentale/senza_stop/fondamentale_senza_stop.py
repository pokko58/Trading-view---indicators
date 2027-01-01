# region imports
from AlgorithmImports import *
import math
import random
from collections import defaultdict
# endregion

# =====================================================================
#  STRATEGIA FONDAMENTALE SENZA STOP LOSS  (solo test, 2004-2019)
#  Stessi acquisti della versione A. Si vende SOLO un titolo rimasto
#  oltre il 20% sotto il prezzo di acquisto per 2 anni di fila.
#  Non serve cambiare nulla: incolla e lancia.
# =====================================================================
VENDITA = "DI_FILA"        # "DI_FILA" = sotto del 20% a ogni controllo mensile per 2 anni
                           # "CONTROLLO" = un solo controllo, 2 anni dopo l'acquisto
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

SLIPPAGE = {"OTTIMISTICO": 0.0002, "BASE": 0.001, "STRESS": 0.003}

SOGLIE = {"roic": 0.15, "crescita": 0.08, "margine": 0.10,      # maggiore di
          "debito": 2.0, "pe": 20.0, "fcfy": 0.05}              # debito e pe: minore di
MINORE_DI = ("debito", "pe")
SCONTO = 0.25              # margine di sicurezza minimo
MAX_POSIZIONI = 20         # 5% del capitale ciascuna, come in media nella versione A
MAX_PER_SETTORE = 8
PERDITA = 0.20             # perdita oltre la quale parte il conteggio
MESI_PERDITA = 24
PAUSA_MESI = 3             # mesi prima di poter ricomprare un titolo venduto
SIMULAZIONI = 300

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


def indici(rendimenti, tassi):
    """Rendimento annuo, Sharpe e perdita massima da rendimenti mensili."""
    capitale, massimo, caduta = 1.0, 1.0, 0.0
    for r in rendimenti:
        capitale *= 1 + r
        massimo = max(massimo, capitale)
        caduta = min(caduta, capitale / massimo - 1)
    extra = [r - t for r, t in zip(rendimenti, tassi)]
    m = sum(extra) / len(extra)
    s = math.sqrt(sum((x - m) ** 2 for x in extra) / (len(extra) - 1))
    return (capitale ** (12 / len(rendimenti)) - 1,
            m / s * math.sqrt(12) if s > 0 else 0.0, caduta)


def da_vendere(regola, prezzo, pos, mese):
    """Regola di vendita, controllata una volta al mese. pos: [prezzo, mese, sotto_da]."""
    perde = prezzo < (1 - PERDITA) * pos[0]
    if not perde:
        pos[2] = None
    elif pos[2] is None:
        pos[2] = mese
    if regola == "DI_FILA":
        return perde and mese - pos[2] >= MESI_PERDITA
    if regola == "CONTROLLO":
        return perde and mese - pos[1] == MESI_PERDITA
    if regola == "12 MESI":
        return mese - pos[1] >= 12
    return False                    # "MAI"


class Posizione:
    def __init__(self, settore):
        self.settore = settore
        self.dati = None            # [prezzo di acquisto, mese, sotto da quale mese]
        self.spy = None
        self.motivo = None


class FondamentaleSenzaStop(QCAlgorithm):

    def initialize(self):
        if VENDITA not in ("DI_FILA", "CONTROLLO"):
            raise ValueError("VENDITA deve essere DI_FILA oppure CONTROLLO")
        self.set_start_date(2004, 1, 1)
        self.set_end_date(2019, 12, 31)
        self.set_cash(10000)
        self.set_brokerage_model(BrokerageName.INTERACTIVE_BROKERS_BROKERAGE,
                                 AccountType.MARGIN)
        self.add_security_initializer(
            lambda s: s.set_slippage_model(ConstantSlippageModel(SLIPPAGE[COSTI])))
        self.settings.free_portfolio_value_percentage = 0.01
        self.spy = self.add_equity("SPY", Resolution.DAILY, leverage=1).symbol
        self.set_benchmark(self.spy)

        self.ultimo = {}            # symbol -> ultima chiusura
        self.fair_value = {}        # symbol -> fair value in prezzo
        self.candidati = {}         # symbol -> Scheda
        self.posizioni = {}         # symbol -> Posizione
        self.pausa = {}             # symbol -> mese da cui si puo' ricomprare
        self.operazioni = []        # (rendimento, extra su SPY, mesi, motivo)
        self.mesi = []              # (strategia, SPY, tasso)
        self.ultimo_mese = None
        self.esposizione = []
        self.massimo, self.caduta = 0.0, 0.0
        self.ordini_rifiutati = 0
        self.nuova_selezione = False

        # Archivio mensile per le simulazioni finali
        self.istanti = []           # (prezzo SPY, tasso mensile)
        self.segnali = []           # ogni mese: titoli che superano tutto, dal piu' scontato
        self.serie = {}             # symbol -> {mese: prezzo rettificato}
        self.universo = []          # rendimento medio di tutte le azioni idonee
        self.attivi = None

        self.universe_settings.resolution = Resolution.DAILY
        self.universe_settings.leverage = 1
        self.universe_settings.schedule.on(self.date_rules.month_start(self.spy))
        self.add_universe(self.seleziona)

    def mese(self):
        return self.time.year * 12 + self.time.month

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
    def supera(s):
        return all(getattr(s, k) < x if k in MINORE_DI else getattr(s, k) > x
                   for k, x in SOGLIE.items())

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
        """40% DCF, 30% multipli storici, 30% multipli dei concorrenti."""
        dcf = min(max(s.fcfy * fattore_dcf(s.crescita), 0.0), 3.0)
        storico = self.da_multipli(s, s.pe5, s.pfcf5, s.ev_ebit5)
        rif = multipli_peer.get(("g", s.gruppo)) or multipli_peer.get(("s", s.settore))
        peer = self.da_multipli(s, *rif) if rif else None
        if storico is None or peer is None:
            return None
        return 0.4 * dcf + 0.3 * storico + 0.3 * peer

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
        schede, prezzi = [], {}
        for f in fondamentali:
            prezzi[f.symbol] = f.price * f.price_factor * f.split_factor
            if (f.price < 5 or f.dollar_volume < 5_000_000
                    or not f.has_fundamental_data or f.market_cap < 1_000_000_000):
                continue
            if f.asset_classification.morningstar_sector_code in (
                    0, MorningstarSectorCode.FINANCIAL_SERVICES,
                    MorningstarSectorCode.REAL_ESTATE):
                continue            # banche e immobiliari richiedono altre metriche
            s = self.leggi(f)
            if s is not None:
                schede.append(s)
        peer = self.multipli_peer(schede)
        minimo = 1 / (1 - SCONTO) - 1        # sconto 25% = potenziale +33,3%
        scelti = []
        for s in schede:
            if self.supera(s):
                rapporto = self.calcola_fair_value(s, peer)
                if rapporto is not None and rapporto - 1 >= minimo:
                    s.potenziale = rapporto - 1
                    scelti.append(s)
        scelti.sort(key=lambda s: s.potenziale, reverse=True)
        self.candidati = {s.symbol: s for s in scelti}
        self.nuova_selezione = True
        self.archivia(prezzi, schede, scelti)
        return list(set(self.candidati) | set(self.posizioni))

    def archivia(self, prezzi, schede, scelti):
        spy = self.securities[self.spy].price
        if spy <= 0:
            return                  # primo giorno: SPY non ha ancora un prezzo
        n = len(self.istanti)
        tasso = self.risk_free_interest_rate_model.get_interest_rate(self.time) / 12
        self.istanti.append((spy, tasso))
        if self.attivi is not None:
            r = [min(prezzi.get(k, p) / p - 1, 2.0) for k, p in self.attivi.items()]
            self.universo.append(sum(r) / len(r) if r else 0.0)
        self.attivi = {s.symbol: s.prezzo for s in schede if s.prezzo > 0}
        self.segnali.append([s.symbol for s in scelti if s.prezzo > 0])
        for k in self.segnali[-1]:
            self.serie.setdefault(k, {})
        for k, valori in self.serie.items():
            p = prezzi.get(k)
            if p is not None and p > 0:
                valori[n] = p

    # --------------------------------------------------------- prezzi
    def on_securities_changed(self, changes):
        for sec in changes.removed_securities:
            if sec.symbol not in self.posizioni:
                self.ultimo.pop(sec.symbol, None)
        for sec in changes.added_securities:
            if sec.symbol == self.spy or sec.symbol in self.ultimo:
                continue
            for barra in self.history[TradeBar](sec.symbol, 10, Resolution.DAILY):
                self.ultimo[sec.symbol] = barra.close

    # ---------------------------------------------------- decisioni a fine giornata
    def on_data(self, data):
        if self.spy not in data.bars:
            return
        if self.nuova_selezione:
            self.nuova_selezione = False
            self.fair_value = {k: self.ultimo[k] * (1 + s.potenziale)
                               for k, s in self.candidati.items() if k in self.ultimo}
        for simbolo, barra in data.bars.items():
            if simbolo != self.spy:
                self.ultimo[simbolo] = barra.close
        capitale = self.portfolio.total_portfolio_value
        self.massimo = max(self.massimo, capitale)
        self.caduta = min(self.caduta, capitale / self.massimo - 1)
        self.esposizione.append(self.portfolio.total_holdings_value / capitale)
        self.fine_mese(capitale)
        self.controlla_entrate(data, capitale)

    def fine_mese(self, capitale):
        """Il primo giorno di borsa del mese: contabilita' e controllo delle vendite."""
        spy, ora = self.securities[self.spy].price, self.mese()
        if self.ultimo_mese is not None and ora == self.ultimo_mese[0]:
            return
        if self.ultimo_mese is not None:
            tasso = self.risk_free_interest_rate_model.get_interest_rate(self.time) / 12
            self.mesi.append((capitale / self.ultimo_mese[1] - 1,
                              spy / self.ultimo_mese[2] - 1, tasso))
        self.ultimo_mese = (ora, capitale, spy)
        for simbolo, p in list(self.posizioni.items()):
            if (p.dati and not p.motivo and simbolo in self.ultimo
                    and da_vendere(VENDITA, self.ultimo[simbolo], p.dati, ora)):
                p.motivo = "P"
                self.market_on_open_order(simbolo, -self.portfolio[simbolo].quantity,
                                          tag="2 anni in perdita")

    def controlla_entrate(self, data, capitale):
        posti = MAX_POSIZIONI - len(self.posizioni)
        if posti <= 0:
            return
        settori = defaultdict(int)
        for p in self.posizioni.values():
            settori[p.settore] += 1
        disponibile = 0.985 * capitale - self.portfolio.total_holdings_value
        for simbolo, p in self.posizioni.items():
            if p.dati is None:      # acquisti gia' ordinati ma non ancora eseguiti
                disponibile -= sum(o.quantity * self.ultimo[simbolo] for o in
                                   self.transactions.get_open_orders(simbolo))
        pronti = []
        for simbolo, s in self.candidati.items():
            fv = self.fair_value.get(simbolo)
            if (fv is None or simbolo in self.posizioni or simbolo not in data.bars
                    or self.mese() < self.pausa.get(simbolo, 0)):
                continue
            close = data.bars[simbolo].close
            if close <= (1 - SCONTO) * fv:
                pronti.append((fv / close, simbolo, s.settore, close))
        pronti.sort(key=lambda x: x[0], reverse=True)
        for _, simbolo, settore, close in pronti:
            if posti <= 0:
                break
            importo = min(capitale / MAX_POSIZIONI, disponibile)
            quantita = int(importo / close)
            if (settori[settore] >= MAX_PER_SETTORE or quantita < 1
                    or importo < 0.02 * capitale):
                continue
            self.posizioni[simbolo] = Posizione(settore)
            self.market_on_open_order(simbolo, quantita)
            disponibile -= quantita * close
            settori[settore] += 1
            posti -= 1

    def on_order_event(self, evento):
        p = self.posizioni.get(evento.symbol)
        if p is None:
            return
        if evento.status in (OrderStatus.INVALID, OrderStatus.CANCELED):
            self.ordini_rifiutati += 1
            if p.dati is None:
                del self.posizioni[evento.symbol]
            else:
                p.motivo = None     # si riprova al controllo successivo
        elif evento.status == OrderStatus.FILLED:
            spy = self.securities[self.spy].open
            if evento.fill_quantity > 0:
                p.dati, p.spy = [evento.fill_price, self.mese(), None], spy
            elif p.dati:
                self.chiudi(p, evento.fill_price, spy, p.motivo or "L")   # L = delistato
                self.pausa[evento.symbol] = self.mese() + PAUSA_MESI
                del self.posizioni[evento.symbol]

    def chiudi(self, p, prezzo, spy, motivo):
        r = prezzo / p.dati[0] - 1
        self.operazioni.append((r, r - (spy / p.spy - 1), self.mese() - p.dati[1], motivo))

    # ------------------------------------------- simulazioni sull'archivio mensile
    def prepara_serie(self):
        """Riempie i buchi; dopo l'ultimo prezzo il titolo e' delistato."""
        self.rend, self.prezzo, self.fine = {}, {}, {}
        for k, valori in self.serie.items():
            primo, ultimo = min(valori), max(valori)
            p, pieni, rend = valori[primo], {}, {}
            for i in range(primo, ultimo + 1):
                nuovo = valori.get(i, p)
                rend[i] = min(nuovo / p - 1, 2.0)
                pieni[i] = p = nuovo
            self.rend[k], self.prezzo[k], self.fine[k] = rend, pieni, ultimo

    def paniere(self, regola, costo):
        """Tutti i segnali, senza limite di posti, equipesati: niente effetto primi acquisti."""
        aperte, pausa, righe, chiuse = {}, {}, [], []
        for i in range(len(self.istanti)):
            if i > 0:
                r = [self.rend[k].get(i, 0.0) for k in aperte]
                righe.append([sum(r) / len(r) if r else self.universo[i - 1], len(r)])
            mosse = 0
            for k, pos in list(aperte.items()):
                delistato = i > self.fine[k]
                p = self.prezzo[k][min(i, self.fine[k])]
                if delistato or da_vendere(regola, p, pos, i):
                    chiuse.append((p / pos[0] - 1, delistato))
                    pausa[k] = i + PAUSA_MESI
                    del aperte[k]
                    mosse += 1
            for k in self.segnali[i]:
                if k not in aperte and i >= pausa.get(k, 0):
                    aperte[k] = [self.prezzo[k][i], i, None]
                    mosse += 1
            if i > 0 and aperte:
                righe[-1][0] -= costo * mosse / len(aperte)
        finali = [self.prezzo[k][min(len(self.istanti) - 1, self.fine[k])] / pos[0] - 1
                  for k, pos in aperte.items()]
        return righe, chiuse, finali

    def portafoglio(self, regola, costo, inizio=0, caso=None):
        """Portafoglio da 20 posti. caso=None: compra prima i piu' scontati."""
        cassa, aperte, pausa, valori, acquisti = 1.0, {}, {}, [], 0
        for i in range(inizio, len(self.istanti)):
            for k, v in list(aperte.items()):
                v[0] *= 1 + self.rend[k].get(i, 0.0)
                delistato = i > self.fine[k]
                if delistato or da_vendere(regola, self.prezzo[k][i], v[1], i):
                    cassa += v[0] * (1 - costo)
                    pausa[k] = i + PAUSA_MESI
                    del aperte[k]
            capitale = cassa + sum(v[0] for v in aperte.values())
            if len(aperte) < MAX_POSIZIONI:
                scelte = self.segnali[i]
                if caso is not None:
                    scelte = caso.sample(scelte, len(scelte))
                for k in scelte:
                    quota = min(capitale / MAX_POSIZIONI, cassa / (1 + costo))
                    if len(aperte) >= MAX_POSIZIONI or quota < 0.02 * capitale:
                        break
                    if k in aperte or i < pausa.get(k, 0):
                        continue
                    cassa -= quota * (1 + costo)
                    aperte[k] = [quota, [self.prezzo[k][i], i, None]]
                    acquisti += 1
            valori.append(cassa + sum(v[0] for v in aperte.values()))
        return valori, acquisti

    # ---------------------------------------------------------------- rapporto
    def on_end_of_algorithm(self):
        self.usati = 0
        costo = SLIPPAGE[COSTI] + 0.001         # slippage + commissione, per lato
        self.scrivi(f"REPORT SENZA STOP v1 {VENDITA} {COSTI}")
        tassi = [t for _, _, t in self.mesi]
        for nome, k in (("STRATEGIA", 0), ("SPY", 1)):
            a, s, d = indici([m[k] for m in self.mesi], tassi)
            self.scrivi(f"{nome} {a * 100:.1f}%/a sharpe{s:.2f} ddmese{d * 100:.0f}%")
            if k == 0:
                self.set_summary_statistic("Rendimento annuo strategia", f"{a:.1%}")
            else:
                self.set_summary_statistic("Rendimento annuo SPY", f"{a:.1%}")
        alpha, beta, t = regressione([m[0] - m[2] for m in self.mesi],
                                     [m[1] - m[2] for m in self.mesi])
        espo = sum(self.esposizione) / max(len(self.esposizione), 1)
        self.scrivi(f"ALPHA {alpha * 1200:.2f}%/a t{t:.2f} beta{beta:.2f} espo{espo:.2f} "
                    f"ddgiorno{self.caduta * 100:.0f}% cap"
                    f"{self.portfolio.total_portfolio_value:.0f} "
                    f"costi{self.portfolio.total_fees:.0f} rifiutati{self.ordini_rifiutati}")
        chiuse = len(self.operazioni)
        spy = self.securities[self.spy].price
        for simbolo, p in self.posizioni.items():
            if p.dati:
                self.chiudi(p, self.ultimo.get(simbolo, p.dati[0]), spy, "A")  # A = aperta
        x = [o[0] for o in self.operazioni]
        self.scrivi(f"OPER chiuse{chiuse} aperte{len(x) - chiuse} "
                    f"positive{sum(r > 0 for r in x)} sotto50%{sum(r < -0.5 for r in x)} "
                    f"sotto90%{sum(r < -0.9 for r in x)}")
        self.prepara_serie()
        self.confronta_regole(costo)
        self.misura_fortuna(costo)
        self.blocchi("M ", [f"{a * 1000:.0f}/{b * 1000:.0f}" for a, b, _ in self.mesi])
        self.blocchi("T ", [f"{r * 100:.0f}{z}{m}" for r, _, m, z in self.operazioni])
        self.scrivi("FINE REPORT", riserva=0)

    def confronta_regole(self, costo):
        """Stessi acquisti, quattro regole di vendita, contro tutte le azioni e SPY."""
        prezzi = [p for p, _ in self.istanti]
        spy = [b / a - 1 for a, b in zip(prezzi, prezzi[1:])]
        tassi = [t for _, t in self.istanti[1:]]
        a, s, d = indici(self.universo, tassi)
        self.scrivi(f"UNIVERSO {a * 100:.1f}%/a sharpe{s:.2f} dd{d * 100:.0f}%")
        meta = len(spy) // 2
        for regola in ("DI_FILA", "CONTROLLO", "MAI", "12 MESI"):
            righe, chiuse, finali = self.paniere(regola, costo)
            r = [x for x, _ in righe]
            extra = [x - u for x, u in zip(r, self.universo)]
            a, s, d = indici(r, tassi)
            m, t = media_t(extra)
            m1, m2 = media_t(extra[:meta])[0], media_t(extra[meta:])[0]
            al, be, ta = regressione([x - z for x, z in zip(r, tassi)],
                                     [x - z for x, z in zip(spy, tassi)])
            tutte = [x for x, _ in chiuse] + finali
            self.scrivi(
                f"R {regola} n{sum(n for _, n in righe) / len(righe):.0f} {a * 100:.1f}%/a "
                f"sh{s:.2f} dd{d * 100:.0f}% exU{m * 1200:.1f} t{t:.1f} "
                f"meta{m1 * 1200:.1f}/{m2 * 1200:.1f} aSPY{al * 1200:.1f} t{ta:.1f} b{be:.2f}")
            self.scrivi(
                f"  oper{len(tutte)} vendute{sum(not z for _, z in chiuse)} "
                f"delist{sum(z for _, z in chiuse)} mediana{mediana(tutte) * 100:.0f}% "
                f"sotto50%{sum(x < -0.5 for x in tutte)} sotto90%{sum(x < -0.9 for x in tutte)}")

    def misura_fortuna(self, costo):
        """Quanto cambia il risultato cambiando i primi acquisti o l'anno di partenza?"""
        prezzi = [p for p, _ in self.istanti]
        anni = (len(prezzi) - 1) / 12
        spy = (prezzi[-1] / prezzi[0]) ** (1 / anni) - 1
        for regola in ("DI_FILA", "CONTROLLO", "12 MESI"):
            caso, esiti, acquisti = random.Random(7), [], 0
            for _ in range(SIMULAZIONI):
                valori, n = self.portafoglio(regola, costo, 0, caso)
                esiti.append((valori[-1]) ** (1 / anni) - 1)
                acquisti += n
            esiti.sort()
            q = [esiti[int(x * (len(esiti) - 1))] * 100 for x in (0.05, 0.25, 0.5, 0.75, 0.95)]
            self.scrivi(f"C {regola} " + "/".join(f"{x:.1f}" for x in q)
                        + f" battonoSPY{sum(e > spy for e in esiti) / len(esiti):.0%}"
                        f" spy{spy * 100:.1f} acquisti{acquisti / len(esiti):.0f}")
            diff = []
            for inizio in range(0, len(prezzi) - 36, 12):
                valori, _ = self.portafoglio(regola, costo, inizio)
                durata = (len(valori) - 1) / 12
                diff.append((valori[-1] ** (1 / durata)
                             - (prezzi[-1] / prezzi[inizio]) ** (1 / durata)) * 100)
            self.scrivi(f"I {regola} " + "/".join(f"{x:.1f}" for x in diff))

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
