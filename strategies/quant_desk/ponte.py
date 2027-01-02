"""Ripete il portafoglio '30 titoli' nel motore di Vibe-Trading, con le sue verifiche statistiche."""
import logging; from comune import *; logging.disable(50)
x = sys.argv[1]; z = np.load(f"r_{x}.npz"); a = a0 - 1; m, ev, tr, run = vibe(z["W"], a, aIS, 1e4, .0005, 1., True); v = json.load(open(run / "artifacts/validation.json")) if (run / "artifacts/validation.json").exists() else {}
mm = metr(ev, a, aIS, 1e4); n = metr(z["eq"], a, aIS, 1e4); k = lambda q: {y: round(float(q[y]), 4) for y in ("cagr", "sharpe", "mdd")}
mc, bo, wf = v.get("monte_carlo", {}), v.get("bootstrap", {}), v.get("walk_forward", {})
r = dict(idea=x, vibe=k(mm), nostro=k(n), operazioni=len(tr), win=m.get("win_rate"), pf=m.get("profit_factor"), mc_p=mc.get("p_value_sharpe"), boot=(bo.get("ci_lower"), bo.get("ci_upper")), finestre=[round(w.get("sharpe", 0), 2) for w in wf.get("windows", [])] or str(wf)[:200]); json.dump(r, open(f"v_{x}.json", "w"), default=float); print(r)
