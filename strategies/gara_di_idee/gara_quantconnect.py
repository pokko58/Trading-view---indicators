# region imports
from AlgorithmImports import *
import math
import numpy as np
# endregion

# =====================================================================
#  GARA DI IDEE v1 (azioni USA, solo studio: NON compra niente)
#  Sei idee a confronto nello stesso test, con regole fissate prima.
#  Non c'e' nessuna riga da cambiare: incolla e premi Backtest.
#  Il grafico resta piatto a 10.000: e' normale, i risultati sono nel log.
# =====================================================================
INIZIO, FINE = (2001, 1, 2), (2019, 12, 31)     # il 2020-2026 resta chiuso

# Regole fissate il 01/01/2027, prima di qualsiasi risultato
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000     # dollari al giorno, media a 50 giorni
POSIZIONI = 30             # portafoglio realistico da 10.000
COMPRA, TIENI = 0.20, 0.40 # si compra nel 20% migliore, si vende fuori dal 40% migliore
MAX_SETTORE = 7
MAX_PESO = 0.10
MESI_BASE = (3, 6, 9, 12)  # revisione a inizio mese, quando i bilanci sono usciti
MESI_SFASATI = (4, 7, 10, 1)
SALTO = (-0.75, 3.0)       # movimenti di un giorno oltre questi limiti vanno confermati
VP_MAX = 15.0
N_CASO = 200
MAX_TITOLI = 15000
ANNO = 252                 # giorni di borsa
IDEE = ["MOMENTUM", "SETTORI", "CASSA", "MIGLIORA", "SCONTO SALE", "TRE INSIEME"]


def slippage(scambi):
    """Costo per lato: i titoli poco scambiati costano di piu'."""
    return 0.001 if scambi > 20e6 else 0.0025 if scambi > 5e6 else 0.005


def numero(x):
    try:
        x = float(x)
        return x if math.isfinite(x) else math.nan
    except Exception:
        return math.nan


def saldo(campo):
    x = numero(campo.three_months)
    return x if x == x else numero(campo.twelve_months)


def dividi(a, b):
    return a / b if a == a and b == b and b > 0 else math.nan


def media_t(v):
    n = len(v)
    if n < 3:
        return 0.0, 0.0
    m, s = float(np.mean(v)), float(np.std(v, ddof=1))
    return m, (m / (s / math.sqrt(n)) if s > 0 else 0.0)


def ranghi(v):
    """Posizione tra 0 (peggiore) e 1 (migliore); i mancanti restano nan."""
    r = np.full(len(v), np.nan)
    ok = np.flatnonzero(np.isfinite(v))
    if len(ok) > 1:
        r[ok[np.argsort(v[ok], kind="stable")]] = np.arange(len(ok)) / (len(ok) - 1)
    return r


class Stato:
    __slots__ = ("i", "ultimo", "n", "scambi", "sospetto", "prezzo", "conti")

    def __init__(self, i):
        self.i = i
        self.ultimo = None      # ultimo prezzo, comprensivo di dividendi e frazionamenti
        self.n = 0
        self.scambi = 0.0
        self.sospetto = False
        self.prezzo = 0.0
        self.conti = {}         # (anno, mese) -> utile operativo del trimestre


class Paniere:
    """Portafoglio simulato con i rendimenti giornalieri, dividendi compresi."""

    def __init__(self, costi=1.0, commissione=0.0):
        self.t, self.v = np.zeros(0, int), np.zeros(0)
        self.cassa = 10000.0
        self.costi, self.commissione = costi, commissione
        self.mesi, self.inizio_mese, self.giri = [], 10000.0, 0.0

    def valore(self):
        return self.cassa + float(self.v.sum())

    def passo(self, R):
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


class GaraDiIdee(QCAlgorithm):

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
        self.anomalie = self.confermati = self.usati = 0
        self.errori = {}
        self.conteggi, self.copertura = [], []
        self.P = {"UNIVERSO": Paniere(costi=0.0)}
        for k in IDEE:
            for v in ("20%", "10%", "30%", "grandi", "sfasato", "stress", "coda"):
                self.P[k, v] = Paniere(costi=2.0 if v == "stress" else 1.0)
            self.P[k, "30 titoli"] = Paniere(commissione=1.0)
        rng = np.random.default_rng(20270101)
        self.voti_caso = rng.random((N_CASO, MAX_TITOLI), dtype=np.float32)
        self.caso = [Paniere(commissione=1.0) for _ in range(N_CASO)]
        self.universe_settings.resolution = Resolution.DAILY
        self.add_universe(self.seleziona)
        self.set_warm_up(timedelta(days=800))

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve la chiusura del giorno prima di tutte le azioni USA, anche poi delistate."""
        ieri = self.time - timedelta(days=1)
        mese = (ieri.year, ieri.month)
        # Primo giorno di borsa del mese: si guardano i dati, si compra alla chiusura dopo
        nuovo = mese != self.mese_visto
        self.mese_visto = mese
        rivedi = nuovo and (ieri.month in MESI_BASE or ieri.month in MESI_SFASATI)
        rivedi = rivedi or (not self.is_warming_up and not self.avviato)
        self.R[:] = 0.0
        self.giorno += 1
        riga = self.L[self.giorno % ANNO]
        riga[:] = 0.0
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
            s.prezzo, s.ultimo = prezzo, p
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
            if rivedi:
                visti.append((s, f))
        if not self.is_warming_up:
            self.avanza(mese)
        if rivedi and len(visti) > 100:
            self.revisione(ieri, visti)
        return []

    def avanza(self, mese):
        tutti = list(self.P.values()) + self.caso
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
        idx, x, sett, gruppo, cap = [], [], [], [], []
        for s, f in visti:
            try:
                v = self.leggi(ieri, s, f)
            except Exception as e:
                k = str(e)[:60]
                self.errori[k] = self.errori.get(k, 0) + 1
                continue
            if v is None or s.n < ANNO or s.prezzo < PREZZO_MIN or s.scambi < SCAMBI_MIN:
                continue
            idx.append(s.i)
            x.append(v[1:])
            cap.append(v[0])
            sett.append(int(f.asset_classification.morningstar_sector_code))
            gruppo.append(int(f.asset_classification.morningstar_industry_group_code))
            self.costo[s.i] = slippage(s.scambi)
        if self.is_warming_up or len(idx) < 100:
            return
        idx, x, sett, gruppo = np.array(idx, int), np.array(x), np.array(sett), np.array(gruppo)
        # Salita da 12 mesi fa a 1 mese fa: l'ultimo mese si salta, di solito rimbalza
        recenti = [(self.giorno - k) % ANNO for k in range(21)]
        mom = self.L[:, idx].sum(axis=0) - self.L[recenti][:, idx].sum(axis=0)
        mom = np.expm1(mom.astype(float))
        voti = self.punteggi(mom, x, sett, gruppo)
        self.conteggi.append(len(idx))
        self.copertura.append([np.isfinite(voti[k]).mean() for k in IDEE])
        self.attesa = (ieri.month, idx, voti, sett, np.array(cap))

    def leggi(self, ieri, s, f):
        b = f.financial_statements
        ce, fc = b.income_statement, b.cash_flow_statement
        trimestre = numero(ce.operating_income.three_months)
        s.conti[ieri.year, ieri.month] = trimestre
        prima = s.conti.get((ieri.year - 1, ieri.month), math.nan)
        cap = numero(f.market_cap)
        if not cap > 0:
            return None
        attivo = saldo(b.balance_sheet.total_assets)
        vp = dividi(numero(ce.total_revenue.twelve_months), cap)
        if not 0 < vp <= VP_MAX:
            vp = math.nan
        # soldi incassati davvero meno utile dichiarato, rispetto alla dimensione
        cassa = dividi(numero(fc.operating_cash_flow.twelve_months)
                       - numero(ce.net_income.twelve_months), attivo)
        # utile operativo del trimestre contro quello dello stesso trimestre di un anno prima
        migliora = dividi(trimestre - prima, attivo)
        return cap, vp, cassa, migliora, dividi(numero(ce.gross_profit.twelve_months), attivo)

    @staticmethod
    def punteggi(mom, x, sett, gruppo):
        vp, cassa, migliora, lordo = x.T
        di_gruppo = np.full(len(mom), np.nan)
        for g in set(gruppo.tolist()) - {0}:
            m = gruppo == g
            if m.sum() >= 5:
                di_gruppo[m] = mom[m].mean()
        rm, rv, rl = ranghi(mom), ranghi(vp), ranghi(lordo)
        return {"MOMENTUM": mom,
                "SETTORI": di_gruppo + 1e-6 * rm,       # a parita' di settore, il piu' forte
                "CASSA": np.where(sett == 103, np.nan, cassa),
                "MIGLIORA": np.where(sett == 103, np.nan, migliora),
                "SCONTO SALE": (rv + rm) / 2,
                "TRE INSIEME": (rv + rm + rl) / 3}

    def esegui(self, mese, idx, voti, sett, cap):
        primo, self.avviato = not self.avviato, True
        base, sfasato = primo or mese in MESI_BASE, primo or mese in MESI_SFASATI
        if base:
            self.P["UNIVERSO"].equipesa(idx, self.costo)
            for k, p in enumerate(self.caso):
                p.rivedi(idx, self.voti_caso[k, idx], sett, self.costo)
        for nome, voto in voti.items():
            o = np.argsort(-voto, kind="stable")        # i mancanti finiscono in fondo
            o = o[:int(np.isfinite(voto).sum())]
            n = len(o)
            if n < 50:
                continue
            if sfasato:
                self.P[nome, "sfasato"].equipesa(idx[o[:n // 5]], self.costo)
            if not base:
                continue
            g = o[cap[o] >= 2e9]
            for v, j in (("20%", o[:n // 5]), ("10%", o[:n // 10]), ("30%", o[:int(.3 * n)]),
                         ("grandi", g[:len(g) // 5]), ("stress", o[:n // 5]), ("coda", o[-(n // 5):])):
                self.P[nome, v].equipesa(idx[j], self.costo)
            self.P[nome, "30 titoli"].rivedi(idx, voto, sett, self.costo)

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
        for p in list(self.P.values()) + self.caso:
            p.fine_mese()
        anni_m = np.array([a for a, _ in self.date_mesi])
        spy = np.array([self.spy_mesi[a, m] / self.spy_mesi[(a, m - 1) if m > 1 else (a - 1, 12)] - 1
                        for a, m in self.date_mesi])
        tassi = np.array([self.tassi[k] for k in self.date_mesi])
        c = np.array(self.conteggi)
        self.scrivi(f"REPORT GARA DI IDEE v1 {INIZIO[0]}-{FINE[0]} mesi{len(spy)} titoli{len(self.stati)} "
                    f"per revisione {c.min()}-{c.max()} anomalie{self.anomalie} confermati{self.confermati}")
        cop = np.array(self.copertura)
        self.scrivi("DATI presenti " + " ".join(f"{k}:{a:.0%}(min{m:.0%})" for k, a, m in
                                                zip(IDEE, cop.mean(axis=0), cop.min(axis=0))))
        for k, n in list(self.errori.items())[:3]:
            self.scrivi(f"ERRORE {n} volte: {k}")
        u = np.array(self.P["UNIVERSO"].mesi)
        for nome, r in (("SPY", spy), ("UNIVERSO senza costi", u)):
            a = self.misure(r, tassi)
            self.scrivi(f"{nome} CAGR{a[0]:.1%} vol{a[1]:.1%} sharpe{a[2]:.2f} sortino{a[3]:.2f} calo{a[4]:.0%}")
        ms = self.misure(spy, tassi)
        fin = np.array([p.valore() for p in self.caso])
        q = np.quantile(fin, [.05, .5, .95])
        self.scrivi(f"CASO {N_CASO} portafogli 5/50/95 {q[0]:.0f}/{q[1]:.0f}/{q[2]:.0f}")
        prima = anni_m <= 2009
        sintesi = []
        for k in IDEE:
            ex = {v: np.array(self.P[k, v].mesi) - u for v in
                  ("20%", "10%", "30%", "grandi", "sfasato", "stress", "coda")}
            e, t = media_t(ex["20%"])
            (e1, t1), (e2, t2) = media_t(ex["20%"][prima]), media_t(ex["20%"][~prima])
            self.scrivi(f"== {k} 20% extra{1200 * e:+.1f}%/a t{t:.2f} | 2001-09 {1200 * e1:+.1f} t{t1:.1f} "
                        f"| 2010-19 {1200 * e2:+.1f} t{t2:.1f} | giri{self.P[k, '20%'].giri / len(u) * 12:.0%}")
            m = {v: media_t(ex[v]) for v in ex}
            self.scrivi("   " + " ".join(f"{v}:{1200 * m[v][0]:+.1f}(t{m[v][1]:.1f})" for v in ex if v != "20%"))
            p = self.P[k, "30 titoli"]
            a = self.misure(p.mesi, tassi)
            x, y = spy - tassi, np.array(p.mesi) - tassi
            beta = float(np.cov(x, y, ddof=1)[0, 1] / max(x.var(ddof=1), 1e-12))
            res = y - beta * x
            al, ta = media_t(res)
            batte = float((fin < p.valore()).mean())
            self.scrivi(f"   30 titoli CAGR{a[0]:.1%} vol{a[1]:.1%} sharpe{a[2]:.2f} sortino{a[3]:.2f} "
                        f"calo{a[4]:.0%} beta{beta:.2f} alpha{1200 * al:+.1f} t{ta:.1f} batte{batte:.0%} "
                        f"giri{p.giri / len(u) * 12:.0%} fine{p.valore():.0f}")
            esiti = [t > 3, e1 > 0 and e2 > 0,
                     sum(m[v][0] > 0 for v in ("10%", "30%", "grandi", "sfasato")) >= 3,
                     a[0] >= 0.10 and a[0] > ms[0] and a[2] > ms[2] and batte >= 0.95,
                     m["stress"][0] > 0, m["coda"][0] < 0]
            self.scrivi("   CRITERI " + " ".join(f"{n + 1}:{'SI' if s else 'NO'}" for n, s in enumerate(esiti))
                        + (" -> PROMOSSA" if all(esiti) else f" -> NO ({sum(esiti)} su 6)"))
            sintesi.append((all(esiti), t, k))
            anni = [f"{j % 100:02d}:{100 * (np.prod(1 + np.array(p.mesi)[anni_m == j]) - 1):.0f}"
                    for j in sorted(set(anni_m.tolist()))]
            self.scrivi("   ANNI " + " ".join(anni))
        self.scrivi("SPY ANNI " + " ".join(f"{j % 100:02d}:{100 * (np.prod(1 + spy[anni_m == j]) - 1):.0f}"
                                           for j in sorted(set(anni_m.tolist()))))
        ok = [s for s in sintesi if s[0]]
        self.scrivi("ESITO " + (f"passa alla fase 2: {max(ok)[2]}" if ok else "nessuna idea promossa"))
        self.scrivi("FINE REPORT")

    def scrivi(self, testo):
        """Il piano gratuito concede 10 KB di log per test: non si superano."""
        self.usati += len(testo) + 22
        if self.usati < 9300:
            self.log(testo)
