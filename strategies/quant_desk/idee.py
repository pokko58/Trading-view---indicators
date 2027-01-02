"""Sei idee dalla libreria 'academic' di Vibe-Trading, SOLO 2000-2018. Uso: python idee.py IDEA uscita.json"""
import importlib, logging; from comune import *; logging.disable(50)
from src.quantlib.multipletesting import deflated_sharpe_ratio, sharpe_ratio
from src.quantlib.timeseries import bootstrap_sharpe
idea, out = sys.argv[1:3]; F = aIS; O, H, L, C, V, D, M = [x[:F] for x in (O, H, L, C, V, D, M)]; cal_ = cal[:F]   # il 2019-2026 non viene nemmeno letto
ID = ["strev", "bab", "high52w", "illiq", "retskew"]; cl = pd.DataFrame(C, cal_, nomi)
def punteggio(x):
    """classifica 0-1 tra i membri dell'indice di quel giorno"""
    # illiq usa prezzo x volume: gli passo un volume tale che close*volume = dollari scambiati davvero
    f = importlib.import_module("src.factors.zoo.academic." + x).compute(dict(close=cl, volume=pd.DataFrame(D, cal_, nomi) / cl)); return f.where(M).rank(axis=1, pct=True)
S = punteggio(idea) if idea != "insieme" else sum(punteggio(x) for x in ID).where(M).rank(axis=1, pct=True)
S = S.to_numpy(); me = (cal_.year * 12 + cal_.month).to_numpy(); fine = np.flatnonzero(np.diff(me) > 0); prima = a0 - 1
def date(modo):
    f = fine[(fine >= prima) & (fine < F - 2)]
    if modo == "meta": return np.array([t + 10 for t in f if t + 11 < F])
    return f[::3] if modo == "trim" else f
lastC = pd.DataFrame(C).ffill().to_numpy()
def gruppo(S, lo, hi, modo="fine", costo=.001):
    """extra mensile netto del gruppo con classifica in (lo, hi] sui membri in parti uguali"""
    d = date(modo); ex, lordo, giri, uni, quando = [], [], [], [], []; w0 = np.zeros(K)
    for z, t in enumerate(d):
        u = d[z + 1] + 1 if z + 1 < len(d) else F - 1; p0 = O[t + 1]; p1 = np.where(np.isnan(O[u]), lastC[u], O[u]) if z + 1 < len(d) else lastC[u]
        ok = M[t] & ~np.isnan(S[t]) & ~np.isnan(p0); g = ok & (S[t] > lo) & (S[t] <= hi); r = p1 / p0 - 1; w = g / g.sum(); giro = np.abs(w - w0).sum()
        m = r[ok].mean(); q = (w[g] * r[g]).sum(); ex.append(q - giro * costo - m); lordo.append(q - m); giri.append(giro); uni.append(m); quando.append(t + 1)
        w0 = np.where(g, w * (1 + np.nan_to_num(r)), 0); w0 /= w0.sum()
    return map(np.array, (ex, lordo, giri, uni, quando))
def tnw(x, q=3):
    e = x - x.mean(); v = e @ e + 2 * sum((1 - k / (q + 1)) * (e[k:] @ e[:-k]) for k in range(1, q + 1)); return float(x.mean() / np.sqrt(v) * len(x))
R = dict(idea=idea, copertura=float((~np.isnan(S) & M)[a0:].sum() / M[a0:].sum()))
ex, lo, gi, un, q = gruppo(S, .8, 1); pm = lambda x, n=12: float(x.mean() * n); h = q < aM
R.update(extra=pm(ex), t=tnw(ex), lordo=pm(lo), t_lordo=tnw(lo), giro_mese=float(gi.mean()), extra_2000_09=pm(ex[h]), extra_2010_18=pm(ex[~h]), mesi=len(ex))
R["varianti"] = {}
for n, a in dict(dieci=(.9, 1), trenta=(.7, 1), meta=(.8, 1, "meta"), trim=(.8, 1, "trim")).items(): x = list(gruppo(S, *a))[0]; R["varianti"][n] = (pm(x, 4 if n == "trim" else 12), tnw(x))
x = list(gruppo(S, .8, 1, "fine", .002))[0]; R["costi_doppi"] = (pm(x), tnw(x)); x = list(gruppo(S, 0, .2, "fine", 0))[1]; R["coda"] = (pm(x), tnw(x))
z = (ex - ex.mean()) / ex.std(); ds = deflated_sharpe_ratio(sharpe_ratio(ex), 50, len(ex), 1 / len(ex) ** .5, float((z**3).mean()), float((z**4).mean())); R["dsr"] = ds.deflated_sharpe_ratio; R["dsr_soglia_annua"] = ds.expected_maximum_sharpe * 12**.5; R["sharpe_extra_annuo"] = ds.observed_sharpe * 12**.5
# ---- 30 titoli
d = date("fine")
def pesi(S):
    W = np.zeros((F, K)); ten = []
    for z, t in enumerate(d):
        v = M[t] & ~np.isnan(S[t]) & ~np.isnan(C[t]); ten = [j for j in ten if v[j] and S[t, j] > .6]; fu = set(ten)
        for j in np.argsort(-np.where(v, S[t], -1), kind="stable"):
            if len(ten) >= 30: break
            if j not in fu and v[j]: ten.append(j)
        W[t:(d[z + 1] if z + 1 < len(d) else F), ten] = 1 / 30
    return W
def corri(W, s=.0005, m=1.): return simula(W, O, C, a0 - 1, F, 1e4, s, m)
W = pesi(S); eq, inn, tr = corri(W); mm = metr(eq, a0 - 1, F, 1e4); pn = np.array([x[3] for x in tr]); R["port"] = dict({k: float(v) for k, v in mm.items()}, operazioni=len(tr), investito=float(inn.mean()))
e2 = corri(W, .001, 2.)[0]; R["port_costi_doppi"] = float(metr(e2, a0 - 1, F, 1e4)["cagr"]); e3 = corri(W, .0005, 0.)[0]; R["port_senza_minimo"] = float(metr(e3, a0 - 1, F, 1e4)["cagr"])
sp = SPY.to_numpy()[a0 - 1:F]; R["spy"] = {k: float(v) for k, v in metr(sp, a0 - 1, F).items()}
# ---- portafogli a caso con la stessa persistenza della classifica (quindi scambi simili)
ac = np.nanmean([pd.Series(S[d[k]]).corr(pd.Series(S[d[k + 1]])) for k in range(len(d) - 1)]); g = np.random.default_rng(7); cc, ss, no = [], [], []
for _ in range(200):
    Y = np.full((F, K), np.nan); y = g.standard_normal(K)
    for t in d: y = ac * y + (1 - ac**2)**.5 * g.standard_normal(K); Y[t] = np.where(M[t] & ~np.isnan(S[t]), y, np.nan); Y[t] = pd.Series(Y[t]).rank(pct=True)
    er, _, trr = corri(pesi(Y)); k = metr(er, a0 - 1, F, 1e4); cc.append(k["cagr"]); ss.append(k["sharpe"]); no.append(len(trr))
R["caso"] = dict(persistenza=float(ac), cagr_mediano=float(np.median(cc)), cagr_p95=float(np.quantile(cc, .95)), batte_cagr=float(np.mean(np.array(cc) < mm["cagr"])), batte_sharpe=float(np.mean(np.array(ss) < mm["sharpe"])), operazioni=float(np.mean(no)))
# ---- avvisi presi dalla skill
b = bootstrap_sharpe(pd.Series(eq).pct_change().dropna().to_numpy() - RF.to_numpy()[a0:F], n_bootstrap=2000, periods_per_year=252, seed=42); R["sharpe_ic95"] = (b["ci_lower"], b["ci_upper"])
R["top5_quota"] = float(np.sort(pn)[-5:].sum() / (eq[-1] - 1e4)); R["utile"] = float(eq[-1] - 1e4)
dm = pd.DataFrame(dict(e=eq, s=sp), cal[a0 - 1:F]).resample("2QE-DEC").last(); rr = dm.pct_change().fillna(dm.iloc[0] / [1e4, sp[0]] - 1); f = np.where(rr.s > .05, "rialzo", np.where(rr.s < -.05, "ribasso", "laterale")); lg = np.log1p(rr.e); R["fasi"] = {k: dict(semestri=int((f == k).sum()), quota=float(lg[f == k].sum() / lg.sum()), media=float(rr.e[f == k].mean()), spy=float(rr.s[f == k].mean())) for k in ("rialzo", "laterale", "ribasso")}
json.dump(R, open(out, "w"), indent=1, default=float); np.savez_compressed(out.replace("json", "npz"), W=W, eq=eq)
# controllo: la classifica non cambia se si tolgono i dati futuri
if idea != "insieme":
    t = int(d[100]); cl = cl.iloc[:t + 1]; D, M, cal_ = D[:t + 1], M[:t + 1], cal_[:t + 1]; u = punteggio(idea).to_numpy()[t]; print(idea, "causale:", np.allclose(u, S[t], equal_nan=True))
