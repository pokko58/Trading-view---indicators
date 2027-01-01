"""Trend sulle criptovalute: backtest delle regole fissate in REGOLE.md.

Uso: python3 cripto_trend.py CARTELLA_DATI IS|OOS|FINTI
CARTELLA_DATI contiene candele.pkl, prodotto da backtest/cripto/scarica.py.
"""
import json
import pathlib
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

INIZIO, FINE_IS, INIZIO_OOS, FINE = "2018-01-01", "2024-03-31", "2024-04-01", "2026-11-29"
BASE = dict(finestre=(20, 50, 100), n=20, passo=7, ritardo=0, segnale="canale", volbersaglio=.40, solo=None,
            costo=.0030, togli=())
VICINE = {
    "finestre corte": dict(finestre=(10, 30, 60)), "finestre lunghe": dict(finestre=(40, 90, 180)),
    "10 monete": dict(n=10), "30 monete": dict(n=30), "ogni giorno": dict(passo=1), "ogni 4 settimane": dict(passo=28),
    "un giorno di ritardo": dict(ritardo=1), "momentum 12 settimane": dict(segnale="momentum"),
    "quantita' uguali": dict(volbersaglio=None), "solo BTC ed ETH": dict(solo=("BTC", "ETH")),
}
STABILI = """USDC BUSD TUSD PAX USDP USDS USDSB SUSD UST USTC FDUSD USDE RLUSD XUSD BFUSD USD1 U DAI KGST
AEUR EUR EURI GBP AUD BRL TRY RUB UAH NGN BIDR IDRT BVND PAXG XAUT XAUM
WBTC WBETH BETH BNSOL STETH WSTETH""".split()


def esclusa(base, tutte):
    if base in STABILI or base.endswith(("BULL", "BEAR")):
        return True
    for coda in ("UP", "DOWN"):  # token a leva: esiste anche la moneta senza suffisso (JUP e SYRUP restano)
        if base.endswith(coda) and base[:-len(coda)] in tutte:
            return True
    # azioni ed ETF in forma di token (AAPLB, SPYB...): quotate dal 2026, nome = simbolo di borsa + B
    return base.endswith("B") and base in AZIONI


AZIONI = set()


def carica(cartella):
    t = pd.read_pickle(pathlib.Path(cartella) / "candele.pkl")
    prima = t.reset_index().groupby("symbol").data.min()
    for s, d in prima.items():
        b = s[:-4]
        if b.endswith("B") and d >= pd.Timestamp("2026-01-01") and b not in ("ARB", "BNB", "SHIB", "BB", "CKB"):
            AZIONI.add(b)
    tutte = {s[:-4] for s in prima.index}
    o, c, q = {}, {}, {}
    for s, g in t.groupby(level=0):
        b = s[:-4]
        if esclusa(b, tutte):
            continue
        g = g.droplevel(0)
        pezzo = (g.index.to_series().diff().dt.days > 3).cumsum()  # buco lungo = moneta nuova (LUNA, rinomine)
        for k, h in g.groupby(pezzo):
            nome = b if k == 0 else f"{b}#{k}"
            o[nome], c[nome], q[nome] = h.open, h.close, h.qvol
    return tuple(pd.DataFrame(x).asfreq("D") for x in (o, c, q))


def riempi(c):
    """Riempie i buchi brevi, mai dopo l'ultimo prezzo."""
    return c.ffill().where(c.bfill().notna())


def canale(c, n):
    """Dentro quando la chiusura e' il massimo di n giorni; fuori sotto il punto medio, che puo' solo salire."""
    alto, basso = c.rolling(n).max().values, c.rolling(n).min().values
    x = c.values
    stato, stop = np.zeros(x.shape[1], bool), np.full(x.shape[1], np.nan)
    out = np.zeros(x.shape)
    for t in range(len(x)):
        ok = np.isfinite(alto[t])
        medio = (alto[t] + basso[t]) / 2
        stop = np.where(stato, np.fmax(stop, medio), np.nan)
        stato &= ok & ~(x[t] < stop)
        nuovo = ~stato & ok & (x[t] >= alto[t])
        stop = np.where(nuovo, medio, stop)
        stato |= nuovo
        out[t] = stato
    return out


class Dati:
    def __init__(self, o, c, q):
        self.c = riempi(c)
        self.o = o.where(o.notna(), self.c.shift()).where(self.c.notna())
        self.giorni, self.nomi = self.c.index, self.c.columns
        self.vol = (self.c.pct_change(fill_method=None).rolling(60).std() * 365 ** .5).values
        self.liq = q.fillna(0).where(self.c.notna()).rolling(30).median().values
        self.eta = self.c.notna().cumsum().values
        self.canali = {}

    def segnale(self, p):
        if p["segnale"] == "momentum":
            return (self.c > self.c.shift(84)).values.astype(float)
        for n in p["finestre"]:
            if n not in self.canali:
                self.canali[n] = canale(self.c, n)
        return sum(self.canali[n] for n in p["finestre"]) / len(p["finestre"])

    def pesi(self, p, passivo=False):
        """Pesi desiderati alla chiusura di ogni giorno, con i soli dati fino a quel giorno."""
        ok = (self.eta >= 100) & (self.liq >= 1e6) & (self.vol > .20) & self.c.notna().values
        ok &= ~np.isin(self.nomi, p["togli"])
        if p["solo"]:
            ok &= np.isin(self.nomi, p["solo"])
        rango = (-np.where(ok, self.liq, -np.inf)).argsort(1, kind="stable").argsort(1)
        ok &= rango < p["n"]
        quante = np.maximum(ok.sum(1, keepdims=True), 1)
        grezzo = (p["volbersaglio"] / np.where(ok, self.vol, np.inf) if p["volbersaglio"] else ok * .45) / quante
        w = np.minimum(np.where(ok, grezzo, 0), .20)
        if not passivo:
            w = w * self.segnale(p)
        return w / np.maximum(w.sum(1, keepdims=True), 1)


def simula(d, W, p, da, a):
    """Ordini all'apertura del giorno dopo la decisione. Restituisce valore giornaliero, guadagno per moneta, altro."""
    i0, i1 = d.giorni.get_loc(pd.Timestamp(da)), d.giorni.get_loc(pd.Timestamp(a))
    O, C = d.o.values, d.c.values
    quote, cassa = np.zeros(C.shape[1]), 1.
    valore, scambiato, esposto = np.empty(i1 - i0 + 1), 0., np.empty(i1 - i0 + 1)
    gioca = np.zeros(C.shape[1])
    lunedi = pd.Timestamp("2018-01-01")
    for t in range(i0, i1 + 1):
        if ((d.giorni[t] - lunedi).days - p["ritardo"]) % p["passo"] == 0:
            pz = O[t]
            vivo = np.isfinite(pz)
            tot = cassa + np.nansum(quote * pz)
            voluto = np.where(vivo, W[t - 1 - p["ritardo"]], 0) * tot
            ora = np.where(vivo, quote * np.nan_to_num(pz), 0)
            delta = voluto - ora
            delta[(np.abs(delta) < .005 * tot) & (voluto > 0)] = 0
            costo = np.abs(delta) * p["costo"]
            cassa -= delta.sum() + costo.sum()
            gioca -= delta + costo
            quote = quote + np.where(vivo, delta / np.where(vivo, pz, 1), 0)
            quote[vivo & (voluto == 0)] = 0
            scambiato += np.abs(delta).sum() / tot
        fine = (quote != 0) & (~np.isfinite(C[t + 1]) if t + 1 < len(C) else False)
        if fine.any():  # tolta dal listino: ultimo prezzo meno 10%
            incasso = quote[fine] * C[t][fine] * .9
            cassa += incasso.sum()
            gioca[fine] += incasso
            quote[fine] = 0
        attivo = np.nansum(quote * C[t])
        valore[t - i0] = cassa + attivo
        esposto[t - i0] = attivo / valore[t - i0]
    gioca += quote * np.nan_to_num(C[i1])
    anni = (i1 - i0 + 1) / 365.25
    return (pd.Series(valore, d.giorni[i0:i1 + 1]), pd.Series(gioca, d.nomi),
            dict(giro_annuo=scambiato / anni, esposizione=esposto.mean()))


def yahoo(simbolo, cartella):
    f = pathlib.Path(cartella) / f"{simbolo}.json"
    if not f.exists():
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}?period1=1483228800&period2={int(time.time())}&interval=1d"
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    r = json.loads(f.read_text())["chart"]["result"][0]
    i = r["indicators"]
    v = i["adjclose"][0]["adjclose"] if "adjclose" in i else i["quote"][0]["close"]
    s = pd.Series(v, pd.to_datetime(r["timestamp"], unit="s").normalize(), dtype=float).dropna()
    return s[~s.index.duplicated()].asfreq("D").ffill()


def settimane(v, base=None):
    """Rendimenti da domenica a domenica; la prima settimana parte dal valore iniziale."""
    s = v[v.index.dayofweek == 6]
    r = s.pct_change(fill_method=None)
    r.iloc[0] = s.iloc[0] / (v.iloc[0] if base is None else base) - 1
    return r


def misure(v, rf):
    """v parte da 1 prima del primo giorno."""
    r = settimane(v, 1.)
    x = r - rf.reindex(r.index)
    anni = len(v) / 365.25
    e = np.concatenate([[1], v.values])
    calo = (e / np.maximum.accumulate(e) - 1).min()
    cagr = v.iloc[-1] ** (1 / anni) - 1
    giu = np.sqrt((np.minimum(x, 0) ** 2).mean())
    return dict(cagr=cagr, volatilita=r.std() * 52 ** .5, sharpe=x.mean() / x.std() * 52 ** .5,
                sortino=x.mean() / giu * 52 ** .5, calo=calo, calmar=cagr / -calo)


def alfa(y, X, ritardi=4):
    """Regressione con errori Newey-West. Restituisce alfa annuo, t, beta."""
    d = pd.concat([y, X], axis=1).dropna()
    Y, Z = d.iloc[:, 0].values, np.column_stack([np.ones(len(d)), d.iloc[:, 1:].values])
    inv = np.linalg.pinv(Z.T @ Z)
    b = inv @ Z.T @ Y
    u = Z * (Y - Z @ b)[:, None]
    S = u.T @ u
    for k in range(1, ritardi + 1):
        G = u[k:].T @ u[:-k]
        S += (1 - k / (ritardi + 1)) * (G + G.T)
    V = inv @ S @ inv
    return b[0] * 52, b[0] / V[0, 0] ** .5, b[1:].tolist()


def prova(d, spy, tb, da, a, completo=True):
    p0 = dict(BASE)
    btc = d.c["BTC"]
    btc = (btc / btc[pd.Timestamp(da) - pd.Timedelta(days=1)])[da:a]
    sp = (spy / spy[pd.Timestamp(da) - pd.Timedelta(days=1)])[da:a]
    rf = (tb.reindex(sp.index).ffill() / 100 / 52)
    Wp = d.pesi(p0, passivo=True)
    pan, _, altro_p = simula(d, Wp, p0, da, a)
    fattori = pd.concat([settimane(pan, 1.), settimane(btc, 1.)], axis=1)
    fattori = fattori.sub(rf.reindex(fattori.index), axis=0)

    def riga(mod, da_=None, a_=None):
        p = {**p0, **mod}
        v, g, altro = simula(d, d.pesi(p), p, da, a)
        y = settimane(v, 1.)
        y = y - rf.reindex(y.index)
        al, t, b = alfa(y[da_:a_], fattori[da_:a_])
        return dict(**misure(v, rf), alfa=al, t=t, beta_paniere=b[0], beta_btc=b[1], **altro), v, g

    R, v, g = riga({})
    tab = {"STRATEGIA": R, "paniere sempre dentro": {**misure(pan, rf), **altro_p},
           "Bitcoin": misure(btc, rf), "SPY": misure(sp, rf)}
    out = dict(valore=v, guadagni=g, riferimenti=pd.concat([pan, btc, sp], axis=1, keys=["paniere", "btc", "spy"]))
    y = settimane(v, 1.) - rf.reindex(settimane(v, 1.).index)
    if completo:
        out["meta"] = {k: alfa(y[x:z], fattori[x:z])[:2] for k, x, z in (("2018-2020", None, "2020-12-31"), ("2021-2024", "2021-01-01", None))} if da == INIZIO else {}
        for nome, m in VICINE.items():
            tab["vicina: " + nome] = riga(m)[0]
    tab["costi ottimistici"], tab["costi stress"] = riga(dict(costo=.001))[0], riga(dict(costo=.006))[0]
    migliore = g.idxmax()
    tab[f"senza {migliore}"] = riga(dict(togli=(migliore,)))[0]
    # stessa esposizione nel tempo, ma spostata: misura se conta QUANDO si sta dentro
    i0, i1 = d.giorni.get_loc(pd.Timestamp(da)), d.giorni.get_loc(pd.Timestamp(a))
    sel = slice(i0 - 1, i1)
    quota = d.pesi(p0)[sel].sum(1) / np.maximum(Wp[sel].sum(1), 1e-12)
    caso = []
    for k in range(8 * 7, len(quota) - 8 * 7, 7):
        W = Wp.copy()
        W[sel] = Wp[sel] * np.roll(quota, k)[:, None]
        caso.append(misure(simula(d, W, p0, da, a)[0], rf)["sharpe"])
    out["batte_caso"], out["n_caso"] = float(np.mean(np.array(caso) < R["sharpe"])), len(caso)
    out["tabella"] = pd.DataFrame(tab).T
    anni = pd.concat([v, out["riferimenti"]], axis=1).rename(columns={0: "strategia"})
    fine = anni.groupby(anni.index.year).last()
    out["anni"] = fine / fine.shift().fillna(1) - 1
    return out


def finti(seme, forza, n=60, giorni=3000):
    """Dati finti con fattore comune; forza > 0 inserisce un trend persistente vero."""
    g = np.random.default_rng(seme)
    idx = pd.date_range("2017-06-01", periods=giorni)

    def deriva(k):
        s = np.repeat(g.choice([-1, 1], (giorni // 60 + 1, k)), 60, axis=0)[:giorni]
        return s * forza
    com = g.standard_t(4, (giorni, 1)) * .022 + deriva(1)
    r = com + g.standard_t(4, (giorni, n)) * .025 + deriva(n) * .5
    c = pd.DataFrame(np.exp(np.cumsum(r, 0)), idx, ["BTC", "ETH"] + [f"X{i}" for i in range(n - 2)])
    for j in range(2, n):  # nascite e morti
        a = g.integers(0, giorni - 400)
        b = a + g.integers(200, giorni)
        c.iloc[:a, j] = np.nan
        c.iloc[b:, j] = np.nan
    o = c.shift().where(c.notna())
    q = pd.DataFrame(np.exp(g.normal(17, 1, n)) * np.exp(g.normal(0, .3, (giorni, n))), idx, c.columns).where(c.notna())
    return o, c, q


def main():
    cartella, modo = sys.argv[1], sys.argv[2]
    spy, tb = yahoo("SPY", cartella), yahoo("%5EIRX", cartella)
    if modo == "FINTI":
        for forza in (0, .01):
            for seme in range(8 if forza == 0 else 2):
                d = Dati(*finti(seme, forza))
                v, _, _ = simula(d, d.pesi(BASE), BASE, INIZIO, FINE_IS)
                w, _, _ = simula(d, d.pesi(BASE, True), BASE, INIZIO, FINE_IS)
                b = d.c["BTC"][INIZIO:FINE_IS] / d.c["BTC"]["2017-12-31"]
                print(forza, seme, "alfa %.3f t %.2f" % alfa(settimane(v, 1.), pd.concat([settimane(w, 1.), settimane(b, 1.)], axis=1))[:2])
        return
    d = Dati(*carica(cartella))
    da, a = (INIZIO, FINE_IS) if modo == "IS" else (INIZIO_OOS, FINE)
    x = prova(d, spy, tb, da, a)
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(x["tabella"].round(3).to_string(), "\n\nalfa per meta':", x.get("meta"), "\nbatte a caso:", x["batte_caso"], "su", x["n_caso"])
    print(x["anni"].round(3).to_string(), "\n", x["guadagni"].sort_values().tail(8).round(3).to_dict(), x["guadagni"].sort_values().head(5).round(3).to_dict())
    dove = pathlib.Path(__file__).parent / "risultati"
    dove.mkdir(exist_ok=True)
    x["tabella"].to_csv(dove / f"{modo}_tabella.csv")
    pd.concat([x["valore"].rename("strategia"), x["riferimenti"]], axis=1).to_csv(dove / f"{modo}_valori.csv")


if __name__ == "__main__":
    main()
