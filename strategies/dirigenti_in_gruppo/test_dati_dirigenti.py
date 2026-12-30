# region imports
from AlgorithmImports import *
from collections import defaultdict
# endregion

# =====================================================================
#  TEST BREVE: arrivano i dati sugli acquisti dei dirigenti?
#  Non compra nulla e non mostra rendimenti. Non c'e' niente da cambiare.
# =====================================================================
TITOLI = ["JPM", "BAC", "INTC", "GE", "T", "KMI", "AAPL", "MSFT"]
# mesi di prova: prima e dopo maggio 2021, quando i dati sono cambiati
MESI = [(2014, 6), (2016, 2), (2019, 3), (2021, 3), (2021, 6), (2022, 2)]


class TestDatiDirigenti(QCAlgorithm):

    def initialize(self):
        self.set_start_date(2022, 3, 1)
        self.set_end_date(2022, 3, 31)
        self.set_cash(10000)
        self.universe_settings.resolution = Resolution.DAILY
        self.righe = defaultdict(int)       # modo -> righe ricevute
        self.chiamate = defaultdict(int)    # modo -> giorni in cui e' arrivato qualcosa
        self.esempi = defaultdict(list)
        self.simboli_dati = []
        self.titoli = [self.add_equity(t, Resolution.DAILY).symbol for t in TITOLI]

        # A: elenco giornaliero di tutte le societa', come nel file precedente
        self.a = self.prova("A", lambda: self.add_universe(
            QuiverInsiderTradingUniverse, "QuiverInsiderTradingUniverse", Resolution.DAILY,
            lambda dati: self.ricevi("A", dati)))
        # B: lo stesso elenco, come nella documentazione attuale
        self.b = self.prova("B", lambda: self.add_universe(
            QuiverInsiderTradingUniverse, lambda dati: self.ricevi("B", dati)))
        # C: i dati chiesti titolo per titolo
        self.prova("C", lambda: self.simboli_dati.extend(
            self.add_data(QuiverInsiderTrading, s).symbol for s in self.titoli))
        # K: controllo, un'altra raccolta gratuita dello stesso fornitore
        self.prova("K", lambda: self.add_universe(
            QuiverQuantCongressUniverse, lambda dati: self.ricevi("K", dati)))
        self.schedule.on(self.date_rules.on(2022, 3, 25), self.time_rules.at(12, 0), self.storico)

    def prova(self, nome, azione):
        try:
            return azione()
        except Exception as e:
            self.log(f"ERRORE {nome}: {str(e)[:250]}")
            return None

    def ricevi(self, modo, dati):
        self.chiamate[modo] += 1
        for x in dati:
            self.righe[modo] += 1
            if modo != "K" and len(self.esempi[modo]) < 4:
                self.esempi[modo].append(self.descrivi(x))
        return []

    def descrivi(self, x):
        pezzi = [f"{x.symbol.value} riga {x.time:%Y-%m-%d}"]
        for campo in ("name", "shares", "price_per_share", "transaction_code",
                      "acquired_disposed_code", "date", "file_date"):
            try:
                v = getattr(x, campo)
                pezzi.append(f"{campo}={str(v)[:24]}")
            except Exception:
                pezzi.append(f"{campo}=MANCA")
        return " ".join(pezzi)

    def on_data(self, data):
        for s in self.simboli_dati:
            if data.contains_key(s):
                self.chiamate["C"] += 1
                self.righe["C"] += sum(1 for _ in data[s])

    def storico(self):
        """Quante righe ci sono in un mese per ogni periodo."""
        for anno, mese in MESI:
            da = datetime(anno, mese, 1)
            a = da + timedelta(days=28)
            conta = []
            for nome, universo in (("A", self.a), ("B", self.b)):
                if universo is not None:
                    n = self.prova(f"storico {nome}", lambda: self.conta(universo, da, a, nome))
                    conta.append(f"{nome}={n}")
            n = self.prova("storico C", lambda: sum(
                len(self.history(s, da, a, Resolution.DAILY)) for s in self.simboli_dati))
            conta.append(f"C={n}")
            self.righe["storico C"] += n or 0
            self.log(f"STORICO {anno}-{mese:02d} righe " + " ".join(conta))

    def conta(self, universo, da, a, nome):
        n = 0
        for giorno in self.history(universo, da, a):
            for x in giorno:
                n += 1
                if n in (1, 50):
                    self.esempi[f"storico {da:%Y-%m}"].append(self.descrivi(x))
        self.righe["storico " + nome] += n
        return n

    def on_end_of_algorithm(self):
        for m, nome in (("A", "elenco, modo vecchio"), ("B", "elenco, modo nuovo"),
                        ("C", "titolo per titolo"), ("K", "controllo Congresso")):
            self.log(f"MODO {m} ({nome}): chiamate {self.chiamate[m]}, righe {self.righe[m]}")
        for modo, righe in self.esempi.items():
            for r in righe[:2]:
                self.log(f"ESEMPIO {modo}: {r}")
        totale = sum(n for m, n in self.righe.items() if m != "K")
        self.log(f"ESITO: DATI ARRIVATI, {totale} righe" if totale
                 else "ESITO: NESSUN DATO SUI DIRIGENTI")
        self.set_summary_statistic("Dati dirigenti", "ARRIVATI" if totale else "NESSUN DATO")
