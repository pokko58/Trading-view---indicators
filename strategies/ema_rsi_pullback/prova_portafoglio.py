"""Ogni operazione del portafoglio deve esistere tra gli esiti calcolati a parte. Uso: python prova_portafoglio.py membri.csv cartella_prezzi"""
import sys
from motore import *
px=sys.argv[2]; spy=load(px+"/SPY.json"); cal=spy.index[spy.index<"2027-01-01"]
names,(o,h,l,c),M,rep=carica(sys.argv[1],px,cal); T,K=c.shape
ult=np.array([np.flatnonzero(~np.isnan(c[:,j]))[-1] for j in range(K)])
ef,es=ema(c,50),ema(c,200);R,A=rsi_atr(h,l,c,14,14);S,B,_=segnali(o,l,c,M,ef,es,R,A,50.,10,.5);G,W,X=esiti(o,h,l,c,B,A,es,2.,2.,0,True,False)
a,b=cal.searchsorted(pd.Timestamp("2000-01-01")),cal.searchsorted(pd.Timestamp("2010-01-01"))
t,j=np.nonzero(S); ok=~np.isnan(G[t,j]); t,j=t[ok],j[ok]; r=G[t,j]/W[t,j]; D={(int(x),round(float(y),8)):int(q) for x,y,q in zip(X[t,j],r,t)}
tot=mis=0; en=[]; rr=[]
for s in range(10):
    eq,ex,tr,sc=portafoglio(o,h,l,c,S,A,es,ult,a,b-1,s,10,.01,.2,0.,2.,2.,0,True,False,np.zeros((1,1)),0,np.zeros(T),np.ones(T,bool))
    for x in tr:
        tot+=1; k=(int(x[3]),round(float(x[0]),8))
        if k in D: en.append(D[k]); rr.append(x[0])
        else: mis+=1
print("operazioni",tot,"non trovate",mis)
m=(t>=a)&(t<b); y=cal.year.to_numpy()
print("lordo medio: tutti i segnali",r[m].mean(),"portafoglio",np.mean(rr))
p=pd.Series(r[m]).groupby(y[t[m]]).agg(["mean","size"]); q=pd.Series(rr).groupby(y[np.array(en)]).agg(["mean","size"]); print(p.join(q,rsuffix="_port").round(4))
# media dei segnali con ogni giorno pesato uguale
print("media per giorno:",pd.Series(r[m]).groupby(t[m]).mean().mean())
