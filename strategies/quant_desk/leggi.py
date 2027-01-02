import json
for x in "strev bab high52w illiq retskew insieme".split():
    r=json.load(open(f"r_{x}.json")); p=r["port"]; s=r["spy"]; c=r["caso"]; v=r["varianti"]
    k=[r["t"]>3, r["extra_2000_09"]>0 and r["extra_2010_18"]>0, sum(y[0]>0 for y in v.values())>=3, p["cagr"]>=.1 and p["cagr"]>s["cagr"] and p["sharpe"]>s["sharpe"] and c["batte_cagr"]>=.95, r["costi_doppi"][0]>0, r["coda"][0]<0, r["dsr"]>.95]
    f=lambda d:{a:(round(b,3) if isinstance(b,float) else b) for a,b in d.items()}
    print("\n##",x,sum(k),"su 7",k); print({a:(round(b,4) if isinstance(b,float) else [round(z,4) for z in b] if isinstance(b,list) else b) for a,b in r.items() if not isinstance(b,dict)}); print("var",{a:[round(z,4) for z in b] for a,b in v.items()}); print("port",f(p)); print("caso",f(c)); print("fasi",{a:f(b) for a,b in r["fasi"].items()})
print("SPY",f(s))
