"""Uso: python valute.py daily.csv [tassi.csv: date,ccy,rate%]  Calcola SOLO l'In-Sample."""
import sys,numpy as np,pandas as pd
IS_END='2018-06-30'
C={'Euro':'EUR','United Kingdom':'GBP','Japan':'JPY','Switzerland':'CHF','Canada':'CAD','Australia':'AUD','New Zealand':'NZD','Norway':'NOK','Sweden':'SEK'}
def load(f):
    d=pd.read_csv(f,parse_dates=['Date']);d=d[d.Country.isin(C)]
    p=d.pivot(index='Date',columns='Country',values='Exchange rate').rename(columns=C)
    return p[p.index<=IS_END].ffill(limit=5)
def orient(p):
    # tutte in dollari per 1 unita' di valuta: serie originali miste, si riconoscono dal livello 2010
    q=p.copy();ref=dict(EUR=1.33,GBP=1.55,JPY=.0114,CHF=.96,CAD=.97,AUD=.92,NZD=.72,NOK=.165,SEK=.139)
    for c in q:
        m=q.loc['2010',c].mean()
        if abs(np.log(m/ref[c]))>abs(np.log(1/m/ref[c])): q[c]=1/q[c]
        assert abs(np.log(q.loc['2010',c].mean()/ref[c]))<.1,c
    return q
def run(p,rate=None,us=None,kind='combo',looks=(21,63,252),n=3,volw=60,covw=120,tv=.15,cap=5.,cost=.0003,fin=.005,every=1,lag=1,start='1999-12-31',shift=0,drop=()):
    p=p.drop(columns=list(drop));r=np.log(p).diff().fillna(0);sr=p.pct_change().fillna(0)
    dt=pd.Series(p.index,index=p.index).diff().dt.days.fillna(0).values/360
    diff=(rate[p.columns].sub(us,axis=0).shift(1).fillna(0) if rate is not None else r*0)
    ex=sr+diff.mul(dt,axis=0)/100
    tr=sum(np.sign(np.log(p).diff(k)) for k in looks)/len(looks)
    rk=diff.rank(axis=1,method='first');k=rk.shape[1];ca=(rk>k-n).astype(float)-(rk<=n).astype(float)
    if rate is None: ca=ca*0
    v=r.rolling(volw).std()*252**.5
    def scale(s):
        w=(s/v).fillna(0);return w
    def tovol(w,i):
        cv=r.iloc[max(0,i-covw+1):i+1].cov().values*252;x=w.values;s=(x@cv@x)**.5
        return x/s if s>0 else x*0
    wT,wC=scale(tr),scale(ca)
    if shift: wT=pd.DataFrame(np.roll(wT.values,shift,0),p.index,p.columns);wC=pd.DataFrame(np.roll(wC.values,shift,0),p.index,p.columns)
    wk=pd.Series(p.index.to_period('W'),index=p.index);last=np.where(wk!=wk.shift(-1))[0][::every]
    W=np.full(p.shape,np.nan);W[0]=0
    for i in last:
        if p.index[i]<pd.Timestamp(start) or i+lag>=len(p):continue
        a=(tovol(wT.iloc[i],i) if kind!='carry' else 0)+(tovol(wC.iloc[i],i) if kind!='trend' else 0)
        cv=r.iloc[max(0,i-covw+1):i+1].cov().values*252;s=(a@cv@a)**.5
        a=a*tv/s if s>0 else a*0
        g=abs(a).sum();a=a*min(1,cap/g) if g>0 else a
        W[i+lag]=a
    W=pd.DataFrame(W,p.index,p.columns).ffill();H=W.shift(1).fillna(0)
    e=(H*ex).sum(axis=1)-W.diff().abs().sum(axis=1).fillna(0)*cost-H.abs().sum(axis=1)*fin*dt
    rf=(us.shift(1).fillna(0)*dt/100 if us is not None else e*0)
    k=p.index>=pd.Timestamp(start)
    return e[k],rf[k],H[k]
def stats(e,rf=None,lab=''):
    t=e+(rf if rf is not None else 0);eq=(1+t).cumprod();y=(e.index[-1]-e.index[0]).days/365.25
    w=e.resample('W').sum();x=w-w.mean();N=len(w);s=(x@x)/N
    for l in range(1,9): s+=2*(1-l/9)*(x.values[l:]@x.values[:-l])/N
    return dict(v=lab,cagr=100*(eq.iloc[-1]**(1/y)-1),exc=100*w.mean()*52,vol=100*w.std()*52**.5,sharpe=w.mean()/w.std()*52**.5,t=w.mean()/(s/N)**.5,dd=100*(eq/eq.cummax()-1).min())
if __name__=='__main__':
    pd.set_option('display.width',200);p=orient(load(sys.argv[1]));print(p.index[0],p.index[-1],p.shape)
    rate=us=None
    if len(sys.argv)>2:
        R=pd.read_csv(sys.argv[2],parse_dates=['date']).pivot(index='date',columns='ccy',values='rate').ffill().reindex(p.index,method='ffill');us=R.pop('USD');rate=R
    p=p['1998-01-01':] if 'EUR' in p else p
    p=p[p.EUR.notna()];
    if rate is not None: rate=rate.loc[p.index];us=us.loc[p.index]
    out=[]
    for k in (['trend'] if rate is None else ['combo','trend','carry']):
        for nm,c,f in [('base',.0003,.005),('ottim',.0001,0),('stress',.0006,.015)]:
            e,rf,H=run(p,rate,us,k,cost=c,fin=f);out.append(stats(e,rf,k+' '+nm))
            if nm=='base':
                out.append(stats(e[:'2008'],rf[:'2008'],k+' 1999-2008'));out.append(stats(e['2009':],rf['2009':],k+' 2009-2018'));print(k,'esposizione media',round(H.abs().sum(axis=1).mean(),2))
    print(pd.DataFrame(out).round(2).to_string(index=False))
