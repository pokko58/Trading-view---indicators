# region imports
from AlgorithmImports import *
import math
import numpy as np
from collections import defaultdict
# endregion

# =====================================================================
#  STUDIO: che cosa avevano in comune, PRIMA di salire, le azioni che poi
#  hanno reso almeno il 20% l'anno per 5 anni? (solo studio: non compra niente)
#  L'unica riga da cambiare e' questa.
# =====================================================================
PERIODO = "STUDIO"         # "PROVA" (2008-2010, controlla solo i dati, nessun risultato)
                           # "STUDIO" (fotografie 2000-2014, risultati fino ad aprile 2019)
# =====================================================================

# Regole fissate il 31/12/2026 (divisione per settore aggiunta il 01/01/2027), prima dei risultati
DATE = {"PROVA": ((2008, 1, 2), (2010, 6, 30)),
        "STUDIO": ((1998, 6, 1), (2019, 5, 31))}
PRIMA_FOTO, ULTIMA_FOTO = 2000, 2014    # una fotografia l'anno, a fine aprile
ANNI = 5
VINCENTE = 1.20 ** ANNI                 # 10.000 che diventano almeno 24.883
GRUPPO_A = range(2000, 2005)            # qui si cerca: i 5 anni finiscono entro aprile 2009
GRUPPO_B = range(2009, 2015)            # qui si verifica: nessun anno in comune con A
PREZZO_MIN = 5.0
SCAMBI_MIN = 1_000_000                  # dollari al giorno, media a 50 giorni
SALTO = (-0.75, 3.0)                    # movimenti di un giorno oltre questi limiti vanno confermati
AUMENTO_MIN = 1.25                      # il tratto deve alzare di un quarto la probabilita'
N_CASO = 500                            # tratti inventati, di confronto
MAX_TITOLI = 40000

# Ogni tratto e' scritto in modo che "alto" sia quello che dovrebbe funzionare
TRATTI = ["PICCOLA", "UTILI/P", "FCF/P", "PATRIM/P", "VENDITE/P", "ROIC", "LORDO/ATT",
          "MARG FCF", "CRESC 1a", "CRESC 3a", "POCO DEB", "POCO INV", "RIACQUISTI",
          "RICERCA", "MOMENTUM", "VIC MAX", "CALMA"]
SETTORI = {101: "MATERIE PRIME", 102: "CONSUMI CICLICI", 103: "FINANZA", 104: "IMMOBILIARE",
           205: "CONSUMI DI BASE", 206: "SALUTE", 207: "SERVIZI PUBBLICI", 308: "COMUNICAZIONI",
           309: "ENERGIA", 310: "INDUSTRIA", 311: "TECNOLOGIA"}


def numero(x):
    """Un campo mancante diventa nan e non zero."""
    try:
        x = float(x)
        return x if math.isfinite(x) else math.nan
    except Exception:
        return math.nan


def flusso(campo):
    return numero(campo.twelve_months)


def saldo(campo):
    x = numero(campo.three_months)
    return x if x == x else numero(campo.twelve_months)


def dividi(a, b):
    return a / b if a == a and b == b and b > 0 else math.nan


def ranghi(v):
    """Posizione tra 0 e 1; i mancanti restano nan, i pari merito hanno la stessa posizione."""
    r = np.full(len(v), np.nan)
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return r
    _, dove, quanti = np.unique(v[ok], return_inverse=True, return_counts=True)
    fine = np.cumsum(quanti)
    r[ok] = ((fine - (quanti - 1) / 2 - 1) / (ok.sum() - 1))[dove]
    return r


def quinto_alto(v):
    """Il 20% dei titoli con il valore piu' alto, tra quelli che hanno il dato."""
    ok = np.flatnonzero(np.isfinite(v))
    g = np.zeros(len(v), bool)
    k = len(ok) // 5
    if k >= 10:
        g[ok[np.argsort(-v[ok], kind="stable")[:k]]] = True
    return g


class Stato:
    __slots__ = ("i", "symbol", "ultimo", "n", "var", "scambi", "mesi", "massimi",
                 "sospetto", "prezzo", "conti", "giorno")

    def __init__(self, i, symbol):
        self.i, self.symbol = i, symbol
        self.ultimo = None      # ultimo prezzo, comprensivo di dividendi e frazionamenti
        self.n = 0
        self.var = 0.0
        self.scambi = 0.0
        self.mesi = []          # ultimi prezzi di fine mese
        self.massimi = []       # massimo di ognuno degli ultimi 12 mesi
        self.sospetto = False
        self.prezzo = 0.0
        self.conti = {}         # anno -> (vendite, attivo, utile, capitalizzazione)
        self.giorno = 0


class TitoliVincenti(QCAlgorithm):

    def initialize(self):
        self.set_start_date(*DATE[PERIODO][0])
        self.set_end_date(*DATE[PERIODO][1])
        self.set_cash(10000)
        self.spy = self.add_equity("SPY", Resolution.DAILY).symbol
        self.stati = {}
        self.per_indice = []
        self.esclusi = set()
        self.oggi = 0
        self.mese = None
        self.foto = {}                          # anno -> fotografia
        self.finiti = {}                        # anno -> risultati dopo 5 anni
        self.anno_fatto = None
        self.anomalie = self.confermati = 0
        self.usati = 0
        self.errori = defaultdict(int)
        rng = np.random.default_rng(20261231)
        self.caso = rng.random((N_CASO, MAX_TITOLI), dtype=np.float32)
        self.universe_settings.resolution = Resolution.DAILY
        self.add_universe(self.seleziona)

    # ============================================================ ogni giorno
    def seleziona(self, fondamentali):
        """Riceve la chiusura del giorno prima di tutte le azioni USA, anche poi delistate."""
        self.oggi += 1
        ieri = self.time - timedelta(days=1)
        mese = (ieri.year, ieri.month)
        nuovo_mese, self.mese = mese != self.mese, mese
        fotografa = ieri.month == 4 and ieri.day >= 24 and self.anno_fatto != ieri.year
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
            r = 0.0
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
            if nuovo_mese or not s.massimi:
                if s.ultimo is not None:
                    s.mesi = s.mesi[-12:] + [s.ultimo]
                s.massimi = s.massimi[-11:] + [p]
            elif p > s.massimi[-1]:
                s.massimi[-1] = p
            s.prezzo, s.ultimo, s.giorno = prezzo, p, self.oggi
            peso = 2 / 51 if s.n >= 50 else 1 / (s.n + 1)
            s.var += peso * (r * r - s.var)
            s.scambi += peso * (scambi - s.scambi)
            s.n += 1
            if fotografa:
                visti.append((s, f))
        if fotografa and len(visti) > 100:
            self.anno_fatto = ieri.year
            self.scatta(ieri.year, visti)
        return Universe.UNCHANGED if self.oggi > 1 else []

    # ======================================================== fotografia annuale
    def scatta(self, anno, visti):
        """Tutto quello che si sapeva quel giorno, per ogni titolo comprabile."""
        righe, chi, settori, luca = [], [], [], []
        for s, f in visti:
            try:
                valori = self.leggi(anno, s, f)
            except Exception as e:
                self.errori[str(e)[:60]] += 1
                continue
            if valori is None:
                continue
            idoneo = s.n >= 250 and s.prezzo >= PREZZO_MIN and s.scambi >= SCAMBI_MIN
            if not idoneo or len(s.mesi) < 12:
                continue
            tratti, passa = valori
            righe.append(tratti)
            chi.append(s.i)
            luca.append(passa)
            settori.append(int(f.asset_classification.morningstar_sector_code))
        if PERIODO == "PROVA":
            return self.rapporto_prova(anno, np.array(righe), chi, settori, luca)
        self.chiudi(anno - ANNI)
        if len(chi) >= 100 and PRIMA_FOTO <= anno <= ULTIMA_FOTO:
            stati = [self.per_indice[i] for i in chi]
            self.foto[anno] = dict(
                chi=np.array(chi), x=np.array(righe), sett=np.array(settori),
                luca=np.array(luca), p0=np.array([s.ultimo for s in stati]),
                spy=self.securities[self.spy].price)

    def leggi(self, anno, s, f):
        cap = numero(f.market_cap)
        if not cap > 0:
            return None
        b = f.financial_statements
        ce, sp, fc = b.income_statement, b.balance_sheet, b.cash_flow_statement
        vendite, utile = flusso(ce.total_revenue), flusso(ce.net_income)
        operativo, lordo = flusso(ce.operating_income), flusso(ce.gross_profit)
        ebitda, ricerca = flusso(ce.ebitda), flusso(ce.research_and_development)
        libero, emesse = flusso(fc.free_cash_flow), flusso(fc.net_common_stock_issuance)
        attivo, patrimonio = saldo(sp.total_assets), saldo(sp.stockholders_equity)
        debito, cassa = saldo(sp.total_debt), saldo(sp.cash_and_cash_equivalents)
        s.conti[anno] = (vendite, attivo, utile, cap)
        manca = (math.nan,) * 4
        prima, prima3 = s.conti.get(anno - 1, manca), s.conti.get(anno - 3, manca)
        if attivo == attivo:                    # bilancio presente senza la voce = zero
            debito = debito if debito == debito else 0.0
            cassa = cassa if cassa == cassa else 0.0
        if vendite == vendite:
            ricerca = abs(ricerca) if ricerca == ricerca else 0.0     # qui le spese hanno il meno
        if libero == libero and emesse != emesse:
            emesse = 0.0
        cresc1 = dividi(vendite, prima[0]) - 1
        c3 = dividi(vendite, prima3[0])
        cresc3 = c3 ** (1 / 3) - 1 if c3 > 0 else math.nan
        roic = dividi(0.75 * operativo, patrimonio + debito - cassa)
        if len(s.mesi) < 12:
            momentum = math.nan
        else:                                   # da 12 mesi fa a 1 mese fa
            momentum = s.mesi[-1] / s.mesi[-12] - 1
        tratti = [-cap, utile / cap, libero / cap, patrimonio / cap, vendite / cap, roic,
                  dividi(lordo, attivo), dividi(libero, vendite), cresc1, cresc3,
                  -dividi(debito, attivo), 1 - dividi(attivo, prima[1]), -emesse / cap,
                  dividi(ricerca, vendite), momentum, s.ultimo / max(s.massimi), -s.var]
        # I filtri di partenza di Luca, tutti insieme
        passa = (roic > 0.15 and cresc3 > 0.08 and dividi(libero, vendite) > 0.10
                 and ebitda > 0 and debito - cassa < 2 * ebitda
                 and utile / cap > 1 / 20 and libero / cap > 0.05)
        return tratti, passa

    # ==================================================== cinque anni dopo
    def chiudi(self, anno):
        f = self.foto.pop(anno, None)
        if f is None:
            return
        stati = [self.per_indice[i] for i in f["chi"]]
        # chi e' uscito dalla Borsa resta fermo all'ultimo prezzo (soldi in cassa, 0%)
        m = np.array([s.ultimo for s in stati]) / f["p0"]
        vince = m >= VINCENTE
        n = len(m)
        x = f["x"]
        gruppi = {nome: quinto_alto(x[:, k]) for k, nome in enumerate(TRATTI)}
        posizioni = np.array([ranghi(x[:, k]) for k in range(len(TRATTI))])
        validi = np.isfinite(posizioni).sum(axis=0)
        somma = np.nansum(posizioni, axis=0)
        gruppi["TUTTI INSIEME"] = quinto_alto(np.where(validi >= 10, somma / np.maximum(validi, 1), np.nan))
        gruppi["TECNOLOGIA"] = f["sett"] == 311
        gruppi["FILTRI LUCA"] = f["luca"]
        # Cosa e' successo DOPO: vendite, utili e prezzo pagato per ogni dollaro di vendite
        dopo = np.full((n, 3), np.nan)
        for j, s in enumerate(stati):
            a, b = s.conti.get(anno), s.conti.get(anno + ANNI)
            if a and b and s.giorno >= self.oggi - 1:
                cv = dividi(b[0], a[0])
                if cv > 0:
                    dopo[j, 0] = cv ** (1 / ANNI) - 1
                    dopo[j, 1] = (b[3] / a[3] / cv) ** (1 / ANNI) - 1
                if a[2] > 0 and b[2] == b[2]:
                    dopo[j, 2] = max(b[2] / a[2], 0) ** (1 / ANNI) - 1
        gruppi["(DOPO) VENDITE"] = quinto_alto(dopo[:, 0])
        gruppi["(DOPO) UTILI"] = quinto_alto(dopo[:, 2])
        esiti = {k: self.misura(g, m, vince) for k, g in gruppi.items()}
        # Tratti inventati: un numero a caso per titolo, sempre lo stesso negli anni
        k = n // 5
        caso = []
        for riga in self.caso[:, f["chi"]]:
            g = np.argpartition(-riga, k)[:k]
            caso.append((vince[g].mean(), m[g].mean()))
        migliori = np.argsort(-m)[:4]
        self.finiti[anno] = dict(
            n=n, vinc=float(vince.mean()), media=float(m.mean()), mediana=float(np.median(m)),
            crolli=float((m < 0.5).mean()),
            usciti=float(np.mean([s.giorno < self.oggi - 1 for s in stati])),
            spy=self.securities[self.spy].price / f["spy"], esiti=esiti, caso=np.array(caso), sett=f["sett"],
            pos=posizioni, m=m, vince=vince, dopo=dopo,
            top=" ".join(f"{stati[j].symbol.value}x{m[j]:.0f}" for j in migliori))

    @staticmethod
    def misura(g, m, vince):
        if g.sum() < 5:
            return None
        v = m[g]
        return (int(g.sum()), float(vince[g].mean()), float(v.mean()), float(np.median(v)),
                float((v < 0.5).mean()))

    # ============================================================== rapporto
    def riassumi(self, nome, anni, esiti=None):
        """Media sulle fotografie: probabilita' di vincente e rendimento, gruppo contro tutti."""
        righe = []
        for a in anni:
            r = self.finiti.get(a)
            e = (esiti or (r["esiti"] if r else {})).get(a if esiti else nome) if r else None
            if e:
                righe.append((e[1], r["vinc"], e[2], r["media"], e[3], r["mediana"], e[4],
                              r["crolli"], e[0]))
        if not righe:
            return None
        t = np.array(righe)
        media = t.mean(axis=0)
        return dict(anni=len(t), prob=media[0], prob_u=media[1], aumento=media[0] / max(media[1], 1e-9),
                    extra=media[2] - media[3], cagr=media[2] ** (1 / ANNI) - media[3] ** (1 / ANNI),
                    mediana=media[4] - media[5], crolli=media[6], n=media[8],
                    positivi=int((t[:, 0] > t[:, 1]).sum()))

    @staticmethod
    def regge(r):
        return r is not None and r["aumento"] >= AUMENTO_MIN and r["extra"] > 0

    def on_end_of_algorithm(self):
        if self.errori:
            self.scrivi("ERRORI " + str(dict(list(self.errori.items())[:3]))[:300])
        if PERIODO == "PROVA":
            return
        self.scrivi(f"REPORT VINCENTI v4 {PERIODO} titoli{len(self.stati)} nonUSA{len(self.esclusi)} "
                    f"anomalie{self.anomalie} confermati{self.confermati}")
        for a, r in sorted(self.finiti.items()):
            copre = np.isfinite(r["pos"]).mean(axis=1)
            self.scrivi(f"F {a} n{r['n']} vinc{r['vinc']:.1%} media x{r['media']:.2f} mediana x{r['mediana']:.2f} "
                        f"SPY x{r['spy']:.2f} crolli{r['crolli']:.0%} usciti{r['usciti']:.0%} "
                        f"dati{copre.mean():.0%} min{copre.min():.0%} {r['top']}")
        tutti = sorted(self.finiti)
        nomi = TRATTI + ["TUTTI INSIEME", "TECNOLOGIA", "FILTRI LUCA", "(DOPO) VENDITE", "(DOPO) UTILI"]
        superati = []
        soglia = self.confronto_caso(tutti)
        for nome in nomi:
            a, b, t = (self.riassumi(nome, g) for g in (GRUPPO_A, GRUPPO_B, tutti))
            ok = self.regge(a) and self.regge(b) and t["positivi"] >= 0.75 * t["anni"] and t["aumento"] > soglia
            if ok and not nome.startswith("("):
                superati.append(nome)
            self.scrivi(f"T {nome} | A {self.breve(a)} | B {self.breve(b)} | anni {self.breve(t)}"
                        + (f" {t['positivi']}/{t['anni']} mediana{t['mediana']:+.2f} crolli{t['crolli']:.0%} n{t['n']:.0f}"
                           if t else "") + (" REGGE" if ok else ""))
        self.scelti_in_a()
        trovati = [k for k, nome in enumerate(TRATTI) if nome in superati]
        if trovati:
            self.per_settore("CRITERI TROVATI, tutti gli anni", trovati, tutti)
        else:
            self.scrivi("SETTORI CRITERI TROVATI: nessun criterio ha retto, niente da dividere")
        for nome, anni in (("A", GRUPPO_A), ("B", GRUPPO_B), ("tutti", tutti)):
            self.cosa_e_successo(nome, anni)
        self.set_summary_statistic("Tratti che reggono", ", ".join(superati) or "nessuno")
        self.scrivi("SUPERATI " + (", ".join(superati) or "nessuno"))
        self.scrivi("FINE REPORT", riserva=0)

    @staticmethod
    def breve(r):
        return f"x{r['aumento']:.2f} {r['cagr'] * 100:+.1f}%/a" if r else "nd"

    def confronto_caso(self, tutti):
        """Aumento che un tratto inventato supera solo 3 volte su 1000."""
        def media(anni):
            r = [self.finiti[a] for a in anni if a in self.finiti]
            if not r:
                return None, None
            v = np.mean([x["caso"] for x in r], axis=0)
            return v[:, 0] / np.mean([x["vinc"] for x in r]), v[:, 1] - np.mean([x["media"] for x in r])
        (la, ea), (lb, eb), (lt, _) = media(GRUPPO_A), media(GRUPPO_B), media(tutti)
        if la is None or lb is None:
            return math.inf
        passa = (la >= AUMENTO_MIN) & (ea > 0) & (lb >= AUMENTO_MIN) & (eb > 0)
        self.scrivi(f"CASO {N_CASO} tratti inventati: passano{passa.mean():.1%} aumento 95%x{np.quantile(lt, .95):.2f} "
                    f"99.7%x{np.quantile(lt, .997):.2f} max x{lt.max():.2f}")
        return float(np.quantile(lt, .997))

    def unisci(self, criteri, anno):
        """I titoli migliori secondo i criteri indicati, uniti a pesi uguali."""
        p = self.finiti[anno]["pos"][criteri]
        validi = np.isfinite(p).sum(axis=0)
        voto = np.where(validi * 2 >= len(criteri), np.nansum(p, axis=0) / np.maximum(validi, 1), np.nan)
        voto[validi == 0] = np.nan
        return quinto_alto(voto)

    def scelti_in_a(self):
        """Prova onesta: tratti scelti guardando solo A, uniti a pesi uguali, giudicati su B."""
        scelti = [k for k, nome in enumerate(TRATTI) if self.regge(self.riassumi(nome, GRUPPO_A))]
        if not scelti:
            return self.scrivi("SCELTI IN A nessuno")
        esiti = {}
        for a in list(GRUPPO_A) + list(GRUPPO_B):
            r = self.finiti.get(a)
            if r is not None:
                esiti[a] = self.misura(self.unisci(scelti, a), r["m"], r["vince"])
        a, b = self.riassumi("", GRUPPO_A, esiti), self.riassumi("", GRUPPO_B, esiti)
        self.scrivi("SCELTI IN A " + ",".join(TRATTI[k] for k in scelti)
                    + f" | A {self.breve(a)} | B {self.breve(b)}"
                    + (f" prob{b['prob']:.1%} contro{b['prob_u']:.1%} crolli{b['crolli']:.0%}" if b else ""))
        self.per_settore("SCELTI IN A, visti in B", scelti, GRUPPO_B)

    def per_settore(self, titolo, criteri, anni):
        """Le societa' che rispettano i criteri, divise per settore: quante sono e quante vincono.
        I numeri sommano le fotografie: la stessa societa' puo' contare in piu' anni."""
        anni = [a for a in anni if a in self.finiti]
        if not anni:
            return
        sett = np.concatenate([self.finiti[a]["sett"] for a in anni])
        vince = np.concatenate([self.finiti[a]["vince"] for a in anni])
        g = np.concatenate([self.unisci(criteri, a) for a in anni])
        self.scrivi(f"SETTORI {titolo}: {','.join(TRATTI[k] for k in criteri)} | "
                    f"scelte{g.sum()} vincenti{(g & vince).sum()}")
        for c, nome in list(SETTORI.items()) + [(None, "SENZA SETTORE")]:
            qui = ~np.isin(sett, list(SETTORI)) if c is None else sett == c
            if not qui.any():
                continue
            n, v = int((g & qui).sum()), int((g & qui & vince).sum())
            self.scrivi(f"S {nome} scelte{n} vincenti{v}" + (f" ({v / n:.1%})" if n else "")
                        + f" | tutto il settore {qui.sum()} ({vince[qui].mean():.1%})")

    def cosa_e_successo(self, nome, anni):
        r = [self.finiti[a] for a in anni if a in self.finiti]
        if not r:
            return
        v = np.concatenate([x["vince"] for x in r])
        d = np.concatenate([x["dopo"] for x in r])
        pezzi = []
        for etichetta, g in (("vincenti", v), ("altri", ~v)):
            q = [np.nanmedian(d[g, k]) * 100 if np.isfinite(d[g, k]).any() else math.nan for k in range(3)]
            pezzi.append(f"{etichetta} vendite{q[0]:+.1f}%/a prezzo/vendite{q[1]:+.1f}%/a utili{q[2]:+.1f}%/a")
        self.scrivi(f"DOPO {nome} mediane: " + " | ".join(pezzi))

    def rapporto_prova(self, anno, x, chi, settori, luca):
        if len(chi) == 0:
            return self.scrivi(f"PROVA {anno} nessun titolo letto")
        copre = np.isfinite(x).mean(axis=0)
        self.scrivi(f"PROVA {anno} titoli{len(chi)} filtriLuca{int(np.sum(luca))} "
                    f"usati_in_totale{len(self.stati)}")
        self.scrivi("SETTORI " + " ".join(f"{t}:{settori.count(c)}" for c, t in SETTORI.items())
                    + f" SENZA:{sum(c not in SETTORI for c in settori)}")
        self.scrivi("COPERTURA " + " ".join(f"{t}:{c:.0%}" for t, c in zip(TRATTI, copre)))
        self.scrivi("MEDIANE " + " ".join(f"{t}:{m:.3g}" for t, m in zip(TRATTI, np.nanmedian(x, axis=0))))
        for j, i in enumerate(chi):
            nome = self.per_indice[i].symbol.value
            if nome in ("IBM", "XOM", "AAPL"):
                self.scrivi(f"ESEMPIO {nome} " + " ".join(f"{t}:{v:.3g}" for t, v in zip(TRATTI, x[j])))

    def scrivi(self, testo, riserva=80):
        """Il piano gratuito concede 10 KB di log per test: non si superano."""
        costo = len(testo) + 22
        if self.usati + costo > 9800 - riserva:
            return
        self.usati += costo
        self.log(testo)
