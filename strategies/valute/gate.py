import sys,io,json,datetime as dt,numpy as np,pandas as pd,multiprocessing as mp,subprocess
import valute as V
d=sys.argv[1]
p=V.orient(V.load(d+'/daily.csv'));p=p['1998-01-01':];p=p[p.EUR.notna()]
def rd(f):
    s=pd.read_csv(f,index_col=0,parse_dates=True).iloc[:,0];s=pd.to_numeric(s,errors='coerce').dropna();s.index=s.index+pd.offsets.MonthBegin(1);return s
M=dict(USD='US',EUR='EZ',GBP='GB',JPY='JP',CHF='CH',CAD='CA',AUD='AU',NZD='NZ',NOK='NO',SEK='SE')
R={k:rd(f'{d}/f_{v}.csv') for k,v in M.items()};c=rd(d+'/f_JPcall.csv');R['JPY']=pd.concat([c[:'2002-04-30'],R['JPY']]);
R=pd.DataFrame({k:s.reindex(p.index,method='ffill') for k,s in R.items()});us=R.pop('USD')
def one(a):
    lab,kw=a;e,rf,H=V.run(p,R,us,**kw);return lab,e,rf,H
var={'trend corto':dict(looks=(10,42,126)),'trend lungo':dict(looks=(63,126,252)),'trend 252':dict(looks=(252,)),'carry 2':dict(n=2),'carry 4':dict(n=4),'vol 120':dict(volw=120),'cov 60':dict(covw=60),'ogni 4 settimane':dict(every=4),'ritardo 1g':dict(lag=2),'senza NOK SEK':dict(drop=('NOK','SEK'))}
J=[]
for k in('combo','trend','carry'):
    for n,c,f in(('base',.0003,.005),('ottim',.0001,0),('stress',.0006,.015),('senza costi',0,0)):J.append((f'{k} {n}',dict(kind=k,cost=c,fin=f)))
J+=[('var '+k,v) for k,v in var.items()]+[('senza '+c,dict(drop=(c,))) for c in p.columns]
rng=np.random.default_rng(1);J+=[('caso',dict(shift=int(s))) for s in rng.integers(120,len(p)-120,200)]
if __name__=='__main__':
    print('mancanti',R.isna().sum().sum(),p.index[0],p.index[-1])
    with mp.Pool() as P: res=P.map(one,J,chunksize=4)
    j=json.load(open(d+'/spy.json'))['chart']['result'][0]
    spy=pd.Series(j['indicators']['adjclose'][0]['adjclose'],pd.to_datetime(j['timestamp'],unit='s').normalize()).dropna()
    e0,rf0=res[0][1],res[0][2];sp=spy.reindex(e0.index,method='ffill').pct_change().fillna(0)
    T=[V.stats(sp-rf0,rf0,'SPY')];T+=[V.stats(e,rf,l) for l,e,rf,H in res if l!='caso']
    for k in(0,4,8):
        l,e,rf,H=res[k];T+=[V.stats(e[:'2008'],rf[:'2008'],l+' 1999-2008'),V.stats(e['2009':],rf['2009':],l+' 2009-2018')]
    T+=[V.stats((sp-rf0)[:'2008'],rf0[:'2008'],'SPY 1999-2008'),V.stats((sp-rf0)['2009':],rf0['2009':],'SPY 2009-2018')]
    T=pd.DataFrame(T).round(2);print(T.to_string(index=False))
    cs=[V.stats(e)['sharpe'] for l,e,rf,H in res if l=='caso'];print('caso: meglio di',100*np.mean(np.array(cs)<V.stats(e0)['sharpe']),'% mediana',np.median(cs),'95pct',np.percentile(cs,95))
    print('esposizione',res[0][3].abs().sum(axis=1).mean(),'corr SPY',np.corrcoef(e0.resample('W').sum(),sp.resample('W').sum())[0,1])
    y=pd.DataFrame({'combo':(1+e0+rf0).groupby(e0.index.year).prod()-1,'SPY':(1+sp).groupby(sp.index.year).prod()-1});print((100*y).round(1).T.to_string())
    # controlli: futuro troncato, e cambio+tassi contro ETF FXA/FXE
    cut=p.index[2500];a=V.run(p[:cut],R[:cut],us[:cut])[2];b=res[0][3].loc[a.index];print('futuro: differenza massima pesi',abs(a-b).iloc[:-3].max().max())
    for t,c in(('FXA','AUD'),('FXE','EUR')):
        j=json.load(open(f'{d}/{t}.json'))['chart']['result'][0];s=pd.Series(j['indicators']['adjclose'][0]['adjclose'],pd.to_datetime(j['timestamp'],unit='s').normalize()).dropna()['2007':'2018-06-29']
        dd=pd.Series(p.index,p.index).diff().dt.days/360;m=(p[c].pct_change()+R[c].shift(1)*dd/100)['2007':]
        n=len(s)/252;print(t,'ETF',100*((s.iloc[-1]/s.iloc[0])**(1/n)-1),'nostro',100*((1+m).prod()**(1/n)-1))
