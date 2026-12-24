import json,collections,numpy as np,pandas as pd
j=json.load(open('A_in_sample_2026-12-24.json')); 
def serie(c,k):
    v=j['charts'][c]['series'][k]['values']; x=pd.Series([a[-1] for a in v],index=pd.to_datetime([a[0] for a in v],unit='s')); return x[~x.index.duplicated(keep='last')]
df=pd.DataFrame({'e':serie('Strategy Equity','Equity'),'b':serie('Benchmark','Benchmark')}).ffill().dropna()
d=df.resample('D').last().dropna(); d=d[d.index.dayofweek<5]
# giorni con SPY invariato = festivi/duplicati
m=d.resample('ME').last(); r=m.pct_change().dropna()
tb={2004:1.4,2005:3.2,2006:4.7,2007:4.4,2008:1.4,2009:.15,2010:.13,2011:.05,2012:.09,2013:.06,2014:.03,2015:.05,2016:.3,2017:.9,2018:1.9,2019:2.1}
rf=np.array([tb[y]/1200 for y in r.index.year])
ex=j['charts']['Exposure']['series']['Equity - Long Ratio']['values']
ex=pd.Series([x[-1] for x in ex],index=pd.to_datetime([x[0] for x in ex],unit='s')).resample('ME').mean().reindex(r.index).ffill()
def st(x,rf):
    e=x-rf; c=(1+x).cumprod(); y=len(x)/12
    return dict(cagr=c.iloc[-1]**(1/y)-1,vol=x.std()*12**.5,sharpe=e.mean()/e.std()*12**.5,sortino=e.mean()*12/(np.sqrt((np.minimum(e,0)**2).mean())*12**.5),ddm=(c/c.cummax()-1).min())
def reg(y,x):
    X=np.c_[np.ones(len(x)),x]; b,*_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s=e@e/(len(y)-2); se=np.sqrt(s*np.linalg.inv(X.T@X)[0,0]); return 'alpha %.2f%% se %.2f t %.2f beta %.2f'%(b[0]*1200,se*1200,b[0]/se,b[1])
print('esposizione',ex.mean(), ex.groupby(ex.index.year).mean().round(2).to_dict())
r['cash']=r.e+(1-ex.clip(upper=1))*rf
mix=.0+ (r.b*ex.mean()+(1-ex.mean())*rf); 
for n,x in dict(strat=r.e,strat_cash=r.cash,spy=r.b,mix=mix).items(): print(n,{k:round(float(v),3) for k,v in st(x,rf).items()})
print('no interessi',reg((r.e-rf).values,(r.b-rf).values)); print('con interessi',reg((r.cash-rf).values,(r.b-rf).values))
for n in 'eb': c=d[n]; print(n,'DD giorn.',(c/c.cummax()-1).min(), (c/c.cummax()-1).idxmin())
y=(1+r[['e','b']]).groupby(r.index.year).prod()-1; print((y*100).round(1).T.to_string())
for a,b in [('2004','2007'),('2008','2009'),('2010','2014'),('2015','2019'),('2004','2011'),('2012','2019')]:
    q=r[a:b]; f=rf[(r.index.year>=int(a))&(r.index.year<=int(b))]; print(a,b,reg((q.e-f).values,(q.b-f).values),'cagr',[round(((1+q[k]).prod()**(12/len(q))-1)*100,1) for k in 'eb'])
O={o['id']:o for o in j['orders'].values()}; spy=d.b
T=[]
for t in j['totalPerformance']['closedTrades']:
    a,b=[pd.Timestamp(t[k]).tz_localize(None).normalize() for k in ('entryTime','exitTime')]
    sp=spy.asof(b)/spy.asof(a)-1; tag=O[t['orderIds'][-1]]['tag'][:1]; w=t['entryPrice']*t['quantity']/d.e.asof(a)
    T.append((t['symbols'][0]['value'],a,b,t['exitPrice']/t['entryPrice']-1,sp,tag,(b-a).days,w,t['profitLoss'],t['totalFees']))
T=pd.DataFrame(T,columns='s a b r spy tag g w pl fee'.split()); T['x']=T.r-T.spy
print(T.groupby('tag').agg(n=('r','size'),r=('r','mean'),x=('x','mean'),g=('g','mean'),pl=('pl','sum'),worst=('r','min')).round(3))
print('tutte r %.3f x %.4f t %.2f mediana x %.3f peso %.3f simboli %d'%(T.r.mean(),T.x.mean(),T.x.mean()/T.x.std()*len(T)**.5,T.x.median(),T.w.mean(),T.s.nunique()))
# t raggruppato per trimestre di ingresso
g=T.groupby(T.a.dt.to_period('Q')).x.sum()-T.groupby(T.a.dt.to_period('Q')).x.size()*T.x.mean(); print('t cluster %.2f'%(T.x.mean()*len(T)/np.sqrt((g**2).sum())))
print('stop oltre -22%%: %d'%((T.tag=='S')&(T.r<-.22)).sum()); print(T.nlargest(8,'r')[['s','a','r','tag','pl']]); print(T.nsmallest(8,'r')[['s','a','b','r','tag']])
print(T.groupby(T.a.dt.year).agg(n=('r','size'),r=('r','mean'),x=('x','mean'),stop=('tag',lambda z:(z=='S').mean())).round(2).T.to_string())
print('fee',T.fee.sum(), 'turn',2*T.w.sum()/16)
print('DD periodo',d.e['2007':'2009'].idxmax(),d.e['2007':'2010'].idxmin())
