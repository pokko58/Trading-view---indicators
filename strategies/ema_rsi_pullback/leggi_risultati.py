import json, sys;Z=json.load(open(sys.argv[1]))
f=lambda d,ks:" ".join(f"{k}={d[k]:.3f}" for k in ks if k in d)
S="n win R t_R extra t_extra pf durata R_base win_base".split(); P="cagr cagr_min cagr_max vol sharpe sortino mdd calmar beta alpha t_alpha n win media_win media_loss pf exp durata serie_win serie_loss esposizione turnover anno_max anno_min".split()
print(Z["dati"],Z["titoli"],"bloccati75",Z["bloccati_rsi75"]);print(Z["copertura_anno"])
for n,x in Z["segnali"].items():
  for k,v in x.items(): print("SEG",n,k,f(v,S))
for n in Z["port"]:
  print("PORT",n,f(Z["port"][n],P));print("  CASO",f(Z["caso"][n],P+["freq","batte_cagr","batte_sharpe","p95_cagr"]));print("  SPY",f(Z["spy"][n],P));print("  PANIERE",f(Z["paniere"][n],P))
for g in("costi_port",): 
  for n,x in Z[g].items():
    for k,v in x.items(): print(g,n,k,f(v,["cagr","sharpe","mdd"]))
for n,v in Z["liquidita_tbill"].items(): print("tbill",n,f(v,["cagr","sharpe","mdd"]))
for n,v in Z["dimensione"].items(): print(n,f(v,["cagr","vol","sharpe","mdd","esposizione","n"]))
for n,v in Z["varianti"].items(): print("VAR",n,f(v,["n","win","R","extra","t_extra"]),f(v["port"],["cagr","sharpe","mdd"]))
for n,v in Z["pezzi"].items(): print("PEZZO",n,f(v,S))
for n,v in Z["migliorie"].items(): print("MIG",n,f(v["segnali"],S),"|",f(v["port"],["cagr","sharpe","mdd","win"]))
for n,v in Z["fasi"].items(): print(n,f(v,v))
print({k:[round(a,3) for a in v] for k,v in Z["anni"].items()})
for n,v in Z["msci_world_2012_2026"].items(): print(n,f(v,P))
for a in Z["walk_forward"]["anni"]: print(a["anno"],a["scelta"],f(a,["R_allenamento","R_prova","extra_prova","n","R_centrale"]))
print(Z["walk_forward"]["R"],Z["walk_forward"]["extra"])
for k in Z:
  if k.startswith("monte"): print(k,json.dumps(Z[k]))
