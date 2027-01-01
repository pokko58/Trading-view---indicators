# region imports
from AlgorithmImports import *
import math
import numpy as np
# endregion

# =====================================================================
#  STRATEGIA VENDITE A SCONTO (azioni USA, solo test, mai ordini reali)
#  Compra le societa' che costano meno rispetto a quanto vendono.
#  Le uniche righe da cambiare tra un test e l'altro sono queste 2.
# =====================================================================
PERIODO = "IN_SAMPLE"      # "IN_SAMPLE" (2001-2019, anni gia' studiati)
                           # "OUT_OF_SAMPLE" (2020-2026): si apre UNA volta sola, alla fine
COSTI = "BASE"             # "OTTIMISTICO" | "BASE" | "STRESS"
# =====================================================================

DATE = {"IN_SAMPLE": ((2001, 1, 2), (2019, 12, 31)),
        "OUT_OF_SAMPLE": ((2020, 1, 2), (2026, 12, 31))}
MOLTIPLICA_COSTI = {"OTTIMISTICO": 0.5, "BASE": 1.0, "STRESS": 2.0}[COSTI]

# Regole fissate il 01/01/2027, prima di qualsiasi risultato
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
POSIZIONI = 30             # circa il 3,3% del capitale ciascuna
COMPRA = 0.20              # si compra solo nel 20% piu' a sconto
TIENI = 0.40               # si vende quando il titolo esce dal 40% piu' a sconto
MAX_SETTORE = 7            # al massimo 7 titoli su 30 nello stesso settore
MAX_PESO = 0.10            # una volta l'anno si riduce chi supera il 10% del capitale
VP_MAX = 15.0              # vendite oltre 15 volte la capitalizzazione: dato sospetto
SALTO = (-0.75, 3.0)       # movimenti di un giorno oltre questi limiti vanno confermati
N_CASO = 200
MAX_TITOLI = 40000


def slippage(scambi):
    """Costo per lato: i titoli poco scambiati costano di piu'."""
    base = 0.001 if scambi > 20e6 else 0.0025 if scambi > 5e6 else 0.005
    return base * MOLTIPLICA_COSTI


def media_t(v):
    n = len(v)
    if n < 3:
        return 0.0, 0.0
    m, s = float(np.mean(v)), float(np.std(v, ddof=1))
    return m, (m / (s / math.sqrt(n)) if s > 0 else 0.0)


def scegli(voti, sett, tenuti, posti, cap_settore):
    """Ordine di acquisto: dal piu' a sconto, rispettando il limite per settore.
    Restituisce (titoli da tenere, titoli da comprare) come posizioni in 'voti'."""
    ordine = np.argsort(-voti, kind="stable")
    n = len(ordine)
    rango = np.empty(n, int)
    rango[ordine] = np.arange(n)
    resta = [j for j in tenuti if rango[j] < TIENI * n]
    conta = {}
    for j in resta:
        conta[sett[j]] = conta.get(sett[j], 0) + 1
    nuovi, gia = [], set(resta)
    for j in ordine[:int(COMPRA * n)]:
        if len(resta) + len(nuovi) >= posti:
            break
        if j in gia or (cap_settore and conta.get(sett[j], 0) >= cap_settore):
            continue
        conta[sett[j]] = conta.get(sett[j], 0) + 1
        nuovi.append(int(j))
    return resta, nuovi


class Stato:
    __slots__ = ("i", "symbol", "ultimo", "n", "scambi", "sospetto", "prezzo")

    def __init__(self, i, symbol):
        self.i, self.symbol = i, symbol
        self.ultimo = None      # ultimo prezzo, comprensivo di dividendi e frazionamenti
        self.n = 0
        self.scambi = 0.0
        self.sospetto = False
        self.prezzo = 0.0


class Paniere:
    """Portafoglio simulato con i rendimenti giornalieri, dividendi compresi."""

    def __init__(self, costi=True, commissione=0.0, stop=None):
        self.t = np.zeros(0, int)               # titoli
        self.v = np.zeros(0)                    # valore di ognuno
        self.e = np.zeros(0)                    # valore all'acquisto
        self.cassa = 10000.0
        self.costi, self.commissione, self.stop = costi, commissione, stop
        self.mesi, self.inizio_mese, self.giri = [], 10000.0, 0.0

    def valore(self):
        return self.cassa + float(self.v.sum())

    def passo(self, R, costo):
        self.v = self.v * (1 + R[self.t])
        if self.stop:
            fuori = self.v <= (1 - self.stop) * self.e
            if fuori.any():
                self.vendi(fuori, costo)

    def vendi(self, fuori, costo):
        incasso = self.v[fuori] * (1 - (costo[self.t[fuori]] if self.costi else 0.0))
        self.giri += float(self.v[fuori].sum()) / max(self.valore(), 1e-9)
        self.cassa += float(incasso.sum()) - self.commissione * int(fuori.sum())
        self.t, self.v, self.e = self.t[~fuori], self.v[~fuori], self.e[~fuori]

    def equipesa(self, titoli, costo):
        """Tutti i titoli indicati, in parti uguali: si paga solo cio' che cambia."""
        tot = self.valore()
        prima = dict(zip(self.t.tolist(), self.v.tolist()))
        quota = tot / max(len(titoli), 1)
        spesa = scambiato = 0.0
        for i in set(prima) | set(titoli.tolist()):
            d = abs((quota if i in self.nuovo_set(titoli) else 0.0) - prima.get(i, 0.0))
            scambiato += d
            spesa += d * costo[i]
        self.giri += scambiato / 2 / tot
        quota = (tot - (spesa if self.costi else 0.0)) / max(len(titoli), 1)
        self.t, self.v = titoli.copy(), np.full(len(titoli), quota)
        self.e, self.cassa = self.v.copy(), 0.0 if len(titoli) else tot

    def nuovo_set(self, titoli):
        if getattr(self, "_chi", None) is not titoli:
            self._chi, self._set = titoli, set(titoli.tolist())
        return self._set

    def rivedi(self, idx, voti, sett, costo, posti, cap_settore):
        """Le stesse regole del portafoglio vero."""
        dove = {int(i): j for j, i in enumerate(idx)}
        tenuti = [dove[int(i)] for i in self.t if int(i) in dove]
        resta, nuovi = scegli(voti, sett, tenuti, posti, cap_settore)
        teniamo = set(int(idx[j]) for j in resta)
        fuori = np.array([int(i) not in teniamo for i in self.t], bool)
        if fuori.any():
            self.vendi(fuori, costo)
        tot = self.valore()
        for k in np.flatnonzero(self.v > MAX_PESO * tot):
            d = self.v[k] - MAX_PESO * tot
            self.cassa += d * (1 - costo[self.t[k]]) - self.commissione
            self.giri += d / tot
            self.e[k] *= 1 - d / self.v[k]
            self.v[k] -= d
        nt, nv = [], []
        for j in nuovi:
            importo = min(0.97 * tot / posti, self.cassa)
            if importo < 0.01 * tot:
                break
            self.cassa -= importo
            nt.append(int(idx[j]))
            nv.append((importo - self.commissione) / (1 + costo[idx[j]]))
        self.t = np.append(self.t, np.array(nt, int))
        self.v, self.e = np.append(self.v, nv), np.append(self.e, nv)

    def fine_mese(self):
        v = self.valore()
        self.mesi.append(v / self.inizio_mese - 1)
        self.inizio_mese = v


class VenditeASconto(QCAlgorithm):

    def initialize(self):
        inizio, fine = DATE[PERIODO]
        self.set_start_date(*inizio)
        self.set_end_date(*fine)
        self.set_cash(10000)
        self.set_brokerage_model(BrokerageName.INTERACTIVE_BROKERS_BROKERAGE, AccountType.MARGIN)
        self.settings.free_portfolio_value_percentage = 0.01
        self.spy = self.add_equity("SPY", Resolution.DAILY, leverage=1).symbol
        self.mondo = self.add_equity("URTH", Resolution.DAILY, leverage=1).symbol   # MSCI World
        self.set_benchmark(self.spy)
        self.stati, self.per_indice, self.esclusi = {}, [], set()
        self.R = np.zeros(MAX_TITOLI)
        self.costo = np.zeros(MAX_TITOLI)
        self.mese = None
        self.anno_fatto = None
        self.attesa = None                      # revisione simulata, eseguita il giorno dopo
        self.piano = None                       # revisione del portafoglio vero
        self.da_comprare = []
        self.comprati_da = {}                   # symbol -> (prezzo, data)
        self.operazioni = []
        self.revisioni = []
        self.righe_mese, self.ultimo_mese = [], None
        self.picco, self.dd = 10000.0, 0.0
        self.anomalie = self.confermati = self.sospetti = self.rifiutati = self.usati = 0
        # Panieri simulati
        self.P = {"UNIVERSO": Paniere(costi=False), "BASE 20%": Paniere(), "piu' a sconto 10%": Paniere(),
                  "30%": Paniere(), "solo grandi": Paniere(), "solo piccole": Paniere(),
                  "senza finanza": Paniere(), "con stop -30%": Paniere(stop=0.30),
                  "CARE 20%": Paniere(), "COPIA": Paniere(commissione=1.0)}
        rng = np.random.default_rng(20270101)
        self.voti_caso = rng.random((N_CASO, MAX_TITOLI), dtype=np.float32)
        self.caso = [Paniere(commissione=1.0) for _ in range(N_CASO)]
        self.universe_settings.resolution = Resolution.DAILY
        self.universe_settings.leverage = 1
        self.add_universe(self.seleziona)
        self.set_warm_up(timedelta(days=420))

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve la chiusura del giorno prima di tutte le azioni USA, anche poi delistate."""
        self.R[:] = 0.0
        ieri = self.time - timedelta(days=1)
        # Una revisione all'avvio, poi una l'anno a fine aprile (bilanci annuali gia' usciti)
        rivedi = not self.is_warming_up and (
            self.anno_fatto is None
            or (ieri.month == 4 and ieri.day >= 24 and self.anno_fatto != ieri.year))
        visti = []
        for f in fondamentali:
            s = self.stati.get(f.symbol)
            scambi = f.dollar_volume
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
                self.R[s.i] = r
            s.prezzo, s.ultimo = prezzo, p
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
            if rivedi:
                visti.append((s, f))
        if not self.is_warming_up:
            self.avanza(ieri)
        if rivedi and len(visti) > 100:
            # una revisione d'avvio in gennaio-aprile non sostituisce quella di fine aprile
            self.anno_fatto = ieri.year if (ieri.month, ieri.day) >= (4, 24) else ieri.year - 1
            return self.revisione(visti)
        return Universe.UNCHANGED if self.stati and self.anno_fatto is not None else []

    def avanza(self, ieri):
        mese = (ieri.year, ieri.month)
        tutti = list(self.P.values()) + self.caso
        if self.mese is not None and mese != self.mese:
            for p in tutti:
                p.fine_mese()
        self.mese = mese
        for p in tutti:
            p.passo(self.R, self.costo)
        if self.attesa is not None:             # segnale di ieri, comprato alla chiusura di oggi
            self.esegui_simulati(*self.attesa)
            self.attesa = None

    # ======================================================== revisione annuale
    def revisione(self, visti):
        idx, vp, sett, cap = [], [], [], []
        for s, f in visti:
            if s.n < 250 or s.prezzo < PREZZO_MIN or s.scambi < SCAMBI_MIN:
                continue
            c = float(f.market_cap)
            v = float(f.financial_statements.income_statement.total_revenue.twelve_months)
            if not (c > 0 and math.isfinite(v) and v > 0):
                continue
            if v / c > VP_MAX:
                self.sospetti += 1
                continue
            idx.append(s.i)
            vp.append(v / c)
            sett.append(int(f.asset_classification.morningstar_sector_code))
            cap.append(c)
            self.costo[s.i] = slippage(s.scambi)
        idx, vp, sett, cap = np.array(idx, int), np.array(vp), np.array(sett), np.array(cap)
        if len(idx) < 50:
            return Universe.UNCHANGED
        self.attesa = (idx, vp, sett, cap)
        # Portafoglio vero: stesse regole, ordini dal prossimo giorno di borsa
        dove = {self.per_indice[i].symbol: j for j, i in enumerate(idx)}
        tenuti = [dove[k] for k in self.comprati_da if k in dove]
        resta, _ = scegli(vp, sett, tenuti, POSIZIONI, MAX_SETTORE)
        ordine = np.argsort(-vp, kind="stable")[:int(COMPRA * len(idx))]
        candidati = [(self.per_indice[idx[j]].symbol, int(sett[j])) for j in ordine]
        self.piano = ({self.per_indice[idx[j]].symbol: int(sett[j]) for j in resta}, candidati)
        self.revisioni.append((self.time.year, len(idx), len(resta)))
        return list({k for k, _ in candidati} | set(self.comprati_da))

    def esegui_simulati(self, idx, vp, sett, cap):
        n = len(idx)
        o = np.argsort(-vp, kind="stable")
        dec = {"BASE 20%": o[:n // 5], "piu' a sconto 10%": o[:n // 10], "30%": o[:int(.3 * n)],
               "con stop -30%": o[:n // 5], "CARE 20%": o[-(n // 5):], "UNIVERSO": o}
        for nome, filtro in (("solo grandi", cap >= 2e9), ("solo piccole", cap < 2e9),
                             ("senza finanza", ~np.isin(sett, (103, 104)))):
            q = o[filtro[o]]
            dec[nome] = q[:len(q) // 5]
        for nome, j in dec.items():
            self.P[nome].equipesa(idx[j], self.costo)
        self.P["COPIA"].rivedi(idx, vp, sett, self.costo, POSIZIONI, MAX_SETTORE)
        for k, p in enumerate(self.caso):
            p.rivedi(idx, self.voti_caso[k, idx], sett, self.costo, POSIZIONI, MAX_SETTORE)

    # ===================================================== portafoglio con ordini
    def on_securities_changed(self, changes):
        for sec in changes.added_securities:
            s = self.stati.get(sec.symbol)
            if s is not None:
                sec.set_slippage_model(ConstantSlippageModel(slippage(s.scambi)))

    def on_data(self, data):
        if self.is_warming_up or self.spy not in data.bars:
            return
        self.contabilita()
        if self.transactions.get_open_orders():
            return
        if self.da_comprare:                    # secondo giorno: le vendite sono eseguite
            self.compra(data)
        elif self.piano:
            self.vendi_usciti(data)

    def vendi_usciti(self, data):
        resta, candidati = self.piano
        self.piano = None
        tot = self.portfolio.total_portfolio_value
        for k in list(self.comprati_da):
            q = self.portfolio[k].quantity
            if q <= 0:
                self.comprati_da.pop(k)
            elif k not in resta:
                self.market_on_open_order(k, -q, tag="uscita")
            elif k in data.bars:
                troppo = q * data.bars[k].close - MAX_PESO * tot
                if troppo > 0 and int(troppo / data.bars[k].close) > 0:
                    self.market_on_open_order(k, -int(troppo / data.bars[k].close), tag="riduci")
        self.da_comprare = [(resta, candidati)]

    def compra(self, data):
        resta, candidati = self.da_comprare.pop()
        tot = self.portfolio.total_portfolio_value
        disponibile = self.portfolio.cash - 0.01 * tot
        conta, posti = {}, POSIZIONI
        for k, c in resta.items():
            if self.portfolio[k].quantity > 0:
                conta[c] = conta.get(c, 0) + 1
                posti -= 1
        for k, c in candidati:
            if posti <= 0:
                break
            if self.portfolio[k].invested or k not in data.bars or conta.get(c, 0) >= MAX_SETTORE:
                continue
            prezzo = data.bars[k].close
            importo = min(0.97 * tot / POSIZIONI, disponibile)
            q = int(importo / prezzo)
            if q < 1:                           # una sola azione costa piu' della quota
                continue
            self.market_on_open_order(k, q)
            disponibile -= q * prezzo
            conta[c] = conta.get(c, 0) + 1
            posti -= 1

    def on_order_event(self, evento):
        if evento.status in (OrderStatus.INVALID, OrderStatus.CANCELED):
            self.rifiutati += 1
        elif evento.status == OrderStatus.FILLED:
            k = evento.symbol
            if evento.fill_quantity > 0:
                self.comprati_da[k] = (evento.fill_price, self.time, self.securities[self.spy].price)
            elif not self.portfolio[k].invested and k in self.comprati_da:
                p, quando, spy = self.comprati_da.pop(k)
                r = evento.fill_price / p - 1
                self.operazioni.append((r, r - (self.securities[self.spy].price / spy - 1),
                                        (self.time - quando).days))

    def contabilita(self):
        tot = self.portfolio.total_portfolio_value
        self.picco = max(self.picco, tot)
        self.dd = min(self.dd, tot / self.picco - 1)
        ora = (self.time.year, self.time.month)
        adesso = (ora, tot, self.securities[self.spy].price, self.securities[self.mondo].price)
        if self.ultimo_mese is None:
            self.ultimo_mese = adesso
        elif ora != self.ultimo_mese[0]:
            u = self.ultimo_mese
            tasso = self.risk_free_interest_rate_model.get_interest_rate(self.time) / 12
            self.righe_mese.append((u[0], tot / u[1] - 1, adesso[2] / u[2] - 1,
                                    adesso[3] / u[3] - 1 if u[3] > 0 else math.nan, tasso))
            self.ultimo_mese = adesso

    # ============================================================== rapporto
    @staticmethod
    def misure(r, tassi):
        """CAGR, volatilita', Sharpe, Sortino, calo massimo su base mensile."""
        r, x = np.array(r), np.array(r) - np.array(tassi)
        g = np.cumprod(1 + r)
        cagr = g[-1] ** (12 / len(r)) - 1
        giu = math.sqrt(float(np.mean(np.minimum(x, 0) ** 2)))
        calo = float((g / np.maximum(np.maximum.accumulate(g), 1) - 1).min())
        return (cagr, r.std(ddof=1) * math.sqrt(12), x.mean() / max(x.std(ddof=1), 1e-9) * math.sqrt(12),
                x.mean() / max(giu, 1e-9) * math.sqrt(12), calo)

    def on_end_of_algorithm(self):
        for p in list(self.P.values()) + self.caso:
            p.fine_mese()
        m = self.righe_mese
        self.scrivi(f"REPORT VENDITE v1 {PERIODO} {COSTI} titoli{len(self.stati)} anomalie{self.anomalie} "
                    f"confermati{self.confermati} sospetti{self.sospetti}")
        if len(m) < 12:
            return self.scrivi("troppo pochi mesi")
        tassi = [x[4] for x in m]
        finale = self.portfolio.total_portfolio_value
        for nome, k in (("STRATEGIA", 1), ("SPY", 2), ("MSCI WORLD", 3)):
            r = [(x[k], x[4]) for x in m if x[k] == x[k]]
            if len(r) < 12:
                continue
            a = self.misure([x[0] for x in r], [x[1] for x in r])
            self.scrivi(f"{nome} mesi{len(r)} CAGR{a[0]:.1%} vol{a[1]:.1%} sharpe{a[2]:.2f} sortino{a[3]:.2f} "
                        f"calo_mensile{a[4]:.0%} calmar{a[0] / max(-a[4], 1e-9):.2f}")
        y = np.array([x[1] - x[4] for x in m])
        x = np.array([x[2] - x[4] for x in m])
        beta = float(np.cov(x, y, ddof=1)[0, 1] / max(x.var(ddof=1), 1e-12))
        self.scrivi(f"FINE cap{finale:.0f} calo_giornaliero{self.dd:.0%} beta{beta:.2f} "
                    f"alpha{(y.mean() - beta * x.mean()) * 1200:.1f}%/a comm{self.portfolio.total_fees:.0f} "
                    f"rifiutati{self.rifiutati} in_portafoglio{len(self.comprati_da)}")
        fin = np.array([p.valore() for p in self.caso])
        copia = self.P["COPIA"].valore()
        q = np.quantile(fin, [.05, .5, .95])
        self.scrivi(f"CASO la copia simulata ({copia:.0f}) batte{(fin < copia).mean():.0%} dei portafogli a caso "
                    f"5/50/95 {q[0]:.0f}/{q[1]:.0f}/{q[2]:.0f}")
        rr = [o[0] for o in self.operazioni]
        if rr:
            v, p = [r for r in rr if r > 0], [r for r in rr if r <= 0]
            extra, t = media_t([o[1] for o in self.operazioni])
            self.scrivi(f"OPER chiuse{len(rr)} vinte{len(v) / len(rr):.0%} mediaV{np.mean(v or [0]):.0%} "
                        f"mediaP{np.mean(p or [0]):.0%} PF{sum(v) / max(-sum(p), 1e-9):.2f} "
                        f"extraSPY{extra:.1%} t{t:.1f} giorni{np.mean([o[2] for o in self.operazioni]):.0f}")
        self.scrivi("REVISIONI " + " ".join(f"{a}:{n}/{k}" for a, n, k in self.revisioni))
        u = np.array(self.P["UNIVERSO"].mesi)
        anni = len(u) / 12
        primo = self.start_date.year
        for nome, p in self.P.items():
            r = np.array(p.mesi)
            cagr = np.prod(1 + r) ** (1 / anni) - 1
            testo = f"P {nome} CAGR{cagr:.1%} giri{p.giri / anni:.0%}"
            if nome != "UNIVERSO":
                e, t = media_t(r - u)
                testo += f" extra{e * 1200:+.1f}%/a t{t:.1f}"
                for da, a in (((2001, 2009), (2010, 2019)) if primo < 2020 else ((2020, 2022), (2023, 2026))):
                    d = (r - u)[max(0, (da - primo) * 12):(a - primo + 1) * 12]
                    if len(d) >= 12:
                        e, t = media_t(d)
                        testo += f" | {da}-{a} {e * 1200:+.1f} t{t:.1f}"
            self.scrivi(testo)
        per_anno = {}
        for (a, _), r, s, _, _ in m:
            g = per_anno.setdefault(a, [1.0, 1.0])
            g[0] *= 1 + r
            g[1] *= 1 + s
        self.scrivi("ANNI strategia/SPY " + " ".join(f"{a}:{100 * (g[0] - 1):.0f}/{100 * (g[1] - 1):.0f}"
                                                     for a, g in per_anno.items()))
        self.blocchi("M ", [f"{1000 * x[1]:.0f}" for x in m])
        self.blocchi("T ", [f"{100 * o[0]:.0f}" for o in self.operazioni])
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
        if self.usati + costo > 9000 - riserva:
            return
        self.usati += costo
        self.log(testo)
