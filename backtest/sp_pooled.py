import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bt import *
from universe import load_universe
U, rep = load_universe("/tmp/sp/members.csv", "/tmp/sp/px")
m = pd.read_csv("/tmp/sp/members.csv")
gone = set(m[m.end_date.notna()].ticker) - set(m[m.end_date.isna()].ticker)
rep_s = dict(listed=rep["listed"], ok=rep["ok"], no_data=len(rep["no_data"]), reused=len(rep["reused_or_mismatch"]),
             short=len(rep["short"]), exited_total=len(gone), exited_with_data=len(gone & set(U)),
             current_total=len(set(m.ticker) - gone), current_with_data=len((set(m.ticker) - gone) & set(U)))
print(rep_s)
t0 = time.time(); rows = []
for tk, (df, allowed) in U.items():
    _, tr, _ = run(df, allowed=allowed, risk_pct=1.0, capital=1e9, max_pos_pct=100, slip_pct=0.0005)
    if len(tr): tr["ticker"] = tk; rows.append(tr)
T = pd.concat(rows, ignore_index=True)
T.to_pickle("/tmp/sp/trades.pkl")
print("trades", len(T), "time", round(time.time() - t0))
# nullo: ingressi casuali, stesse uscite
t0 = time.time(); nulls = []
for sd in range(10):
    rr = []
    for tk, (df, allowed) in U.items():
        _, tr, _ = run(df, allowed=allowed, capital=1e9, slip_pct=0.0005, random_entry_prob=0.01, seed=sd * 1000 + sum(map(ord, tk)) % 997)
        if len(tr): rr.append(tr.R.to_numpy())
    nulls.append(np.concatenate(rr))
pd.to_pickle(nulls, "/tmp/sp/nulls.pkl")
print("null done", round(time.time() - t0), [round(x.mean(), 3) for x in nulls][:5], np.mean([len(x) for x in nulls]))
json.dump(dict(rep_s, no_data_list=rep["no_data"]), open("/tmp/sp/universe_report.json", "w"))
