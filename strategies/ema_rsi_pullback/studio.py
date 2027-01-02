"""Studio completo. Uso: python studio.py membri.csv cartella_prezzi uscita.json [is|tutto]"""
import sys, json, itertools, time
from motore import *
mem, px, out, modo = sys.argv[1:5]
spy = load(px + "/SPY.json"); cal = spy.index[spy.index < "2027-01-01"]; spy = spy.reindex(cal)
irx = json.load(open(px + "/^IRX.json"))["chart"]["result"][0]
rf = pd.Series(irx["indicators"]["quote"][0]["close"], index=pd.to_datetime(irx["timestamp"], unit="s").normalize(), dtype=float).dropna()
rf = (rf[~rf.index.duplicated()].reindex(cal).ffill().fillna(0) / 100 / 252)
names, (o, h, l, c), M, rep = carica(mem, px, cal); T, K = c.shape
ultimo = np.array([np.flatnonzero(~np.isnan(c[:, j]))[-1] for j in range(K)]); print(rep, K, "titoli", flush=True)
i = lambda d, s="left": int(cal.searchsorted(pd.Timestamp(d), s))
a0, aIS = i("2000-01-01"), i("2019-01-01"); PER = {"IS 2000-2018": (a0, aIS), "2000-2009": (a0, i("2010-01-01")), "2010-2018": (i("2010-01-01"), aIS)}
if modo == "tutto": PER.update({"OOS 2019-2026": (aIS, T), "2000-2026": (a0, T)})
mese = (cal.year * 12 + cal.month).to_numpy(); COSTI = dict(ottimistico=.0003, base=.001, stress=.0025)
_c = {}
def E(n): return _c.setdefault(("e", n), None) if _c.get(("e", n)) is not None else _c.__setitem__(("e", n), ema(c, n)) or _c[("e", n)]
def calc(p, maxg=0, target=True, esci=False):
    ef, es = E(p["fast"]), E(p["slow"]); k = (p["rsi"], p["atr"])
    if k not in _c: _c[k] = rsi_atr(h, l, c, *k)
    R, A = _c[k]; S, B, bl = segnali(o, l, c, M, ef, es, R, A, p["soglia"], p["finestra"], p["tol"])
    G, W, X = esiti(o, h, l, c, B, A, es, p["k"], p["rr"], maxg, target, esci); return dict(S=S, B=B, A=A, es=es, G=G, W=W, X=X, bl=bl)
def tcl(t, v):
    """media e t con errori raggruppati per mese"""
    m = v.mean(); s = np.bincount(mese[t] - mese[0], weights=v - m); return float(m), float(m / np.sqrt((s ** 2).sum()) * len(v))
def netto(q, costo): return q["G"] - costo * (2 * q["W"] + q["G"])
def confronto(q, a, b, costo=.001, filtro=None):
    """segnali contro tutti i titoli in trend dello stesso giorno (stesse uscite)"""
    N = netto(q, costo); ok = ~np.isnan(N); BB = q["B"] & ok; media = np.where(BB, N, 0).sum(1) / np.maximum(BB.sum(1), 1)
    S = q["S"] & ok; S = S & filtro[:, None] if filtro is not None else S.copy(); S[:a] = False; S[b:] = False
    t, j = np.nonzero(S); v = N[t, j]; m, tm = tcl(t, v); e, te = tcl(t, v - media[t]); w = v > 0
    BB[:a] = False; BB[b:] = False
    return dict(n=len(v), win=float(w.mean()), R=m, t_R=tm, extra=e, t_extra=te, pf=float(v[w].sum() / -v[~w].sum()), vinc=float(v[w].mean()), perd=float(v[~w].mean()),
                durata=float((q["X"][t, j] - t).mean()), R_base=float(N[BB].mean()), win_base=float((N[BB] > 0).mean()))
zero = np.zeros(T); si = np.ones(T, bool); nop = np.zeros((1, 1))
def port(q, a, b, seeds, N=10, risk=.01, tetto=.2, costo=.001, p=P0, maxg=0, target=True, esci=False, prio=nop, caso=None, tasso=zero, filtro=si, dett=False):
    sg = q["S"] if caso is None else q["B"]; pr = prio if caso is None else np.full((T, 1), caso); R = []; curve = []; idx = cal[a:b]
    for s in seeds:
        eq, ex, tr, sc = portafoglio(o, h, l, c, sg, q["A"], q["es"], ultimo, a, b - 1, s, N, risk, tetto, costo, p["k"], p["rr"], maxg, target, esci, pr, int(caso is not None), tasso, filtro)
        e = pd.Series(eq, idx); m = metriche(e, rf, spy.close); m.update(metriche_trade(tr), esposizione=ex.mean(), turnover=sc / (len(idx) / 252)); R.append(m); curve.append(e)
    r = pd.DataFrame(R); d = {k: float(v) for k, v in r.mean().items()}; d.update(cagr_min=float(r.cagr.min()), cagr_max=float(r.cagr.max()))
    return (d, r, curve) if dett else d
Z = dict(dati=rep, titoli=K); t00 = time.time(); q = calc(P0); qs = {}
Z["bloccati_rsi75"] = int(q["bl"])
Z["segnali"] = {n: {k: confronto(q, *ab, v) for k, v in COSTI.items()} for n, ab in PER.items()}
S50, S200 = range(50), range(1000, 1200)
Z["spy"] = {n: metriche(spy.close.iloc[a:b], rf) for n, (a, b) in PER.items()}
# paniere in parti uguali degli stessi titoli (ribilanciato ogni giorno, senza costi): misura quanto gonfia la mancanza dei titoli spariti
ret = np.full((T, K), np.nan); ret[1:] = c[1:] / c[:-1] - 1; Mi = np.vstack([np.zeros((1, K), bool), M[:-1]]) & ~np.isnan(ret)
pan = pd.Series(np.cumprod(1 + np.where(Mi, ret, 0).sum(1) / np.maximum(Mi.sum(1), 1)), index=cal); Z["paniere"] = {n: metriche(pan.iloc[a:b], rf, spy.close) for n, (a, b) in PER.items()}
Z["copertura_anno"] = {int(y): int(M[cal.year == y].sum(1).mean()) for y in range(2000, 2027)}
Z["port"] = {}; Z["caso"] = {}; freq = {}
for n, (a, b) in PER.items():
    d, r, cu = port(q, a, b, S50, dett=True); Z["port"][n] = d; freq = q["S"][a:b].sum() / q["B"][a:b].sum(); rep_cu = cu[int((r.cagr - r.cagr.median()).abs().argmin())]
    dn, rn, _ = port(q, a, b, S200, caso=freq, dett=True); Z["caso"][n] = dict(dn, freq=float(freq), batte_cagr=float((rn.cagr < d["cagr"]).mean()), batte_sharpe=float((rn.sharpe < d["sharpe"]).mean()), p95_cagr=float(rn.cagr.quantile(.95)))
    if n in ("IS 2000-2018", "2000-2026"):
        rep_cu.to_csv(out.replace(".json", "_curva.csv"))
        mr = rep_cu.resample("ME").last().pct_change().dropna().to_numpy(); g = np.random.default_rng(0); nn = 10000; L = 6
        st = g.integers(0, len(mr) - L, (nn, 20)); pth = np.cumprod(1 + mr[(st[:, :, None] + np.arange(L)).reshape(nn, 120)], 1); dd = (pth / np.maximum.accumulate(np.maximum(pth, 1), 1) - 1).min(1)
        Z["montecarlo " + n] = {str(k): dict(perdita=float((pth[:k, -1] < 1).mean()), raddoppio=float((pth[:k, -1] >= 2).mean()), dimezza=float((pth[:k].min(1) < .5).mean()), finale_5_50_95=[float(x) for x in np.quantile(pth[:k, -1], [.05, .5, .95])], dd_mediano=float(np.median(dd[:k])), dd_5=float(np.quantile(dd[:k], .05)), dd_peggiore=float(dd[:k].min())) for k in (1000, 5000, 10000)}
print("centrale", round(time.time() - t00), flush=True)
a, b = a0, aIS
Z["costi_port"] = {n: {k: port(q, *PER[n], range(20), costo=v) for k, v in COSTI.items()} for n in PER if n[:2] in ("IS", "OO")}
Z["liquidita_tbill"] = {n: port(q, *PER[n], range(20), tasso=rf.to_numpy()) for n in PER if n[:2] in ("IS", "OO")}
Z["dimensione"] = {f"rischio {r:.1%} tetto {t:.0%} posizioni {N}": port(q, a, b, range(20), N=N, risk=r, tetto=t) for N, r, t in [(10, .005, .2), (10, .01, .2), (10, .02, .2), (5, .01, .2), (10, .01, .1), (20, .01, .05), (10, .05, 1.), (10, .1, 1.)]}
# varianti vicine, un parametro alla volta
V = [("fast", 20), ("fast", 40), ("fast", 60), ("slow", 150), ("slow", 250), ("rsi", 10), ("rsi", 21), ("soglia", 45), ("soglia", 55), ("atr", 10), ("atr", 20), ("k", 1.5), ("k", 2.5), ("k", 3.), ("rr", 1.5), ("rr", 2.5), ("rr", 3.), ("finestra", 5), ("finestra", 20), ("tol", 0.), ("tol", 1.)]
Z["varianti"] = {}
for k, v in [("centrale", 0)] + V:
    p = dict(P0, **{k: v}) if k != "centrale" else P0; x = calc(p); z = dict(confronto(x, a, b)); z["port"] = {m: w for m, w in port(x, a, b, range(20), p=p).items() if m in ("cagr", "sharpe", "mdd")}; Z["varianti"][f"{k}={v}"] = z
print("varianti", round(time.time() - t00), flush=True)
# pezzi della regola
B = q["B"]; cond = {}
Rsi = _c[(14, 14)][0]; rp = np.vstack([np.full((1, K), np.nan), Rsi[:-1]])
for n, s in {"solo trend (prezzo > EMA200, EMA50 > EMA200)": B, "trend + RSI che risale sopra 50": B & (rp <= 50) & (Rsi > 50), "trend + RSI <= 50 (compra in discesa)": B & (Rsi <= 50), "regola completa": q["S"]}.items():
    cond[n] = confronto(dict(q, S=s), a, b)
Z["pezzi"] = cond
# miglioramenti dichiarati
s200 = (spy.close > spy.close.rolling(200).mean()).to_numpy(); mom = np.full((T, K), np.nan); mom[126:] = c[126:] / c[:-126] - 1
MG = {"centrale": {}, "M1 SPY sopra SMA200": dict(filtro=s200), "M2 senza target, esce sotto EMA200": dict(target=False, esci=True), "M3 precedenza ai piu' forti a 6 mesi": dict(prio=mom), "M4 uscita a 60 giorni": dict(maxg=60)}
Z["migliorie"] = {}
for n, kw in MG.items():
    x = calc(P0, **{k: v for k, v in kw.items() if k in ("maxg", "target", "esci")}); Z["migliorie"][n] = dict(segnali=confronto(x, a, b, filtro=kw.get("filtro")), port=port(x, a, b, range(20) if "prio" not in kw else [0], **kw))
# fasi di mercato: semestri di SPY
sem = (cal.year * 2 + (cal.month > 6)).to_numpy(); N_ = netto(q, .001); okk = ~np.isnan(N_); BBk = B & okk; med = np.where(BBk, N_, 0).sum(1) / np.maximum(BBk.sum(1), 1)
_, _, cu = port(q, a0, PER[list(PER)[-1]][1] if modo == "tutto" else aIS, S50, dett=True); rp_ = pd.concat([x.pct_change() for x in cu], axis=1).mean(axis=1); rs_ = spy.close.pct_change()
fas = {}; rig = []
for s in np.unique(sem[a0:(T if modo == "tutto" else aIS)]):
    w = np.flatnonzero(sem == s); rs = spy.close.iloc[w[-1]] / spy.close.iloc[w[0] - 1] - 1; f = "rialzista" if rs > .05 else "ribassista" if rs < -.05 else "laterale"
    x = q["S"][w] & okk[w]; tt, jj = np.nonzero(x); v = N_[w[tt], jj]; rig.append((f, rs, float((1 + rp_.reindex(cal[w]).fillna(0)).prod() - 1), v, v - med[w[tt]]))
for f in ("rialzista", "laterale", "ribassista"):
    z = [r for r in rig if r[0] == f]; v = np.concatenate([r[3] for r in z]); e = np.concatenate([r[4] for r in z])
    fas[f] = dict(semestri=len(z), spy_medio=float(np.mean([r[1] for r in z])), strategia_medio=float(np.mean([r[2] for r in z])), n=len(v), win=float((v > 0).mean()), R=float(v.mean()), extra=float(e.mean()))
Z["fasi"] = fas
ann = pd.DataFrame({"strategia": rp_, "spy": rs_}).loc[rp_.index[0]:].fillna(0); Z["anni"] = {int(y): [float((1 + g[k]).prod() - 1) for k in g] for y, g in ann.groupby(ann.index.year)}
if modo == "tutto":
    u = load(px + "/URTH.json").close.reindex(cal).ffill(); w0 = i("2012-02-01"); Z["msci_world_2012_2026"] = dict(urth=metriche(u.iloc[w0:], rf), spy=metriche(spy.close.iloc[w0:], rf), strategia=port(q, w0, T, range(20)))
    # walk-forward: 27 combinazioni, 7 anni di scelta, 1 anno di prova
    gr = {(s, k, r): calc(dict(P0, soglia=s, k=k, rr=r)) for s in (45., 50., 55.) for k in (1.5, 2., 3.) for r in (1.5, 2., 3.)}; wf = []
    def racc(x, ya, yb, limite=None):
        N = netto(x, .001); ok = ~np.isnan(N); BB = x["B"] & ok; md = np.where(BB, N, 0).sum(1) / np.maximum(BB.sum(1), 1); S = x["S"] & ok; z = np.zeros(T, bool); z[ya:yb] = True; S = S & z[:, None]
        if limite: S = S & (x["X"] < limite)  # solo operazioni gia' chiuse alla data della scelta
        t, j = np.nonzero(S); return t, N[t, j], N[t, j] - md[t]
    for y in range(2007, 2027):
        ya, yb, yc = i(f"{y-7}-01-01"), i(f"{y}-01-01"), i(f"{y+1}-01-01"); sc = {g: racc(x, ya, yb, yb)[1].mean() for g, x in gr.items()}; g = max(sc, key=sc.get); t, v, e = racc(gr[g], yb, yc); t2, v2, e2 = racc(gr[(50., 2., 2.)], yb, yc)
        wf.append((y, g, sc[g], t, v, e, v2.mean()))
    t = np.concatenate([w[3] for w in wf]); v = np.concatenate([w[4] for w in wf]); e = np.concatenate([w[5] for w in wf])
    Z["walk_forward"] = dict(anni=[dict(anno=w[0], scelta=w[1], R_allenamento=float(w[2]), R_prova=float(w[4].mean()), extra_prova=float(w[5].mean()), n=len(w[4]), R_centrale=float(w[6])) for w in wf], R=tcl(t, v), extra=tcl(t, e))
json.dump(Z, open(out, "w"), indent=1, default=float); print("fine", round(time.time() - t00))
