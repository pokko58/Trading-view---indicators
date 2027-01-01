import sys,json,pathlib,numpy as np,pandas as pd,multiprocessing as mp
sys.path.insert(0,str(pathlib.Path(__file__).parent));from scarica import spot
O=pathlib.Path(sys.argv[1]);S0='2020-02-15';S1=sys.argv[2] if len(sys.argv)>2 else '2024-10-31'
BAN={'USDCUSDT','BUSDUSDT','TUSDUSDT','FDUSDUSDT','PAXGUSDT','EURUSDT','BTCDOMUSDT','DEFIUSDT'}
sy=[f.stem for f in sorted((O/'fund').glob('*.pkl')) if f.stem not in BAN]
def rd(k,s):return pd.read_pickle(O/k/f'{s}.pkl')
ix=pd.date_range('2020-01-01',S1)
P=pd.DataFrame({s:rd('perp',s).close for s in sy}).reindex(ix);Q=pd.DataFrame({s:rd('perp',s).qvol for s in sy}).reindex(ix)
X=pd.DataFrame({s:rd('spot',spot(s)).close for s in sy}).reindex(ix)
P,Q,X=P.astype(float),Q.astype(float),X.astype(float)
# evento alle 00:00 di D+1 appartiene al giorno D (posizione gia' aperta alla chiusura di D-1)
def fd(s):
    r=rd('fund',s).rate;return r.groupby((r.index-pd.Timedelta(minutes=5)).normalize()).sum()
F=pd.DataFrame({s:fd(s) for s in sy}).reindex(ix).astype(float)
ok=P.notna()&X.notna()&F.notna()
pr=P.pct_change(fill_method=None);xr=X.pct_change(fill_method=None)
us=pd.read_csv(O/'f_US.csv',index_col=0,parse_dates=True).iloc[:,0].dropna();us.index=us.index+pd.offsets.MonthBegin(1);rf=us.reindex(ix,method='ffill')/100/365
def run(ent=.10,ex=.03,look=7,n=10,only=None,lag=1,cost=.001,shift=0,drop=(),full=False):
    V=Q.rolling(30,min_periods=30).mean().where(ok)
    if only:V=V[list(only)].reindex(columns=V.columns)
    if drop:V=V.drop(columns=list(drop)).reindex(columns=V.columns)
    rk=V.rank(axis=1,ascending=False).values;fa=(F.rolling(look,min_periods=look).mean()*365).values;o=ok.values
    pos=np.zeros(P.shape);c=np.zeros(P.shape[1],bool)
    for i in range(len(ix)):
        keep=c&(fa[i]>=ex)&(rk[i]<=1.5*n)&o[i];c=keep|((fa[i]>ent)&(rk[i]<=n)&o[i]);pos[i]=c
    if shift:pos=np.roll(pos,shift,0)*o
    W=pos*.7/np.maximum(pos.sum(1,keepdims=True),5)
    H=np.vstack([np.zeros((lag+1,W.shape[1])),W[:-(lag+1)]])  # decisa a i, eseguita a chiusura i+lag, rende da i+lag+1
    pnl=H*np.nan_to_num((xr-pr).values+F.values);tr=abs(np.vstack([H[1:],H[-1:]])-H).sum(1)*2*cost
    e=pnl.sum(1)-tr+rf.values*(1-H.sum(1)/.7)
    d=pd.DataFrame(dict(r=e,rf=rf.values,exp=H.sum(1),cost=tr,fund=(H*np.nan_to_num(F.values)).sum(1)),index=ix)[S0:]
    return (d,pd.DataFrame(pnl,ix,sy)[S0:],pd.DataFrame(H,ix,sy)[S0:]) if full else d
def st(d,lab=''):
    x=(d.r-d.rf).resample('W').sum();a=x-x.mean();N=len(x);s=a@a/N
    for l in range(1,9):s+=2*(1-l/9)*(a.values[l:]@a.values[:-l])/N
    q=(1+d.r).cumprod();return dict(v=lab,cagr=100*(q.iloc[-1]**(365/len(d))-1),exc=100*x.mean()*52,vol=100*x.std()*52**.5,sharpe=x.mean()/x.std()*52**.5,t=x.mean()/(s/N)**.5,dd=100*(q/q.cummax()-1).min())
def f(a):return a[0],run(**a[1])
VAR={'ingresso 5%':dict(ent=.05),'ingresso 15%':dict(ent=.15),'ingresso 20%':dict(ent=.2),'media 3g':dict(look=3),'media 14g':dict(look=14),'media 30g':dict(look=30),'5 monete':dict(n=5),'20 monete':dict(n=20),'solo BTC ETH':dict(only=('BTCUSDT','ETHUSDT')),'ritardo 1g':dict(lag=2)}
if __name__=='__main__':
    print(len(sy),'monete; scarti giornalieri spot-perpetuo oltre 10%:');z=(xr-pr).where(ok).stack();print((z.abs()>.1).sum())
    d,pn,H=run(full=True);best=pn.sum().idxmax()
    J=[('base',{}),('ottimistico',dict(cost=.0005)),('stress',dict(cost=.002)),('senza costi',dict(cost=0)),('senza '+best,dict(drop=(best,)))]+[('var '+k,v) for k,v in VAR.items()]
    rng=np.random.default_rng(1);J+=[('caso',dict(shift=int(s))) for s in rng.integers(60,len(ix)-60,200)]
    with mp.Pool() as p:R=p.map(f,J,chunksize=5)
    j=json.load(open(O/'spy.json'))['chart']['result'][0];s=pd.Series(j['indicators']['adjclose'][0]['adjclose'],pd.to_datetime(j['timestamp'],unit='s').normalize()).dropna().reindex(ix,method='ffill')
    sp=pd.DataFrame(dict(r=s.pct_change(),rf=rf))[S0:].fillna(0);b=pd.DataFrame(dict(r=X.BTCUSDT.pct_change(),rf=rf))[S0:]
    T=[st(x,l) for l,x in R if l!='caso']+[st(sp,'SPY'),st(b,'BTC')]
    for l,x in(('base',d),('SPY',sp)):
        T+=[st(x[:'2021'],l+' 2020-21'),st(x['2022':],l+' 2022-24')]
    print(pd.DataFrame(T).round(2).to_string(index=False))
    cs=np.array([st(x)['sharpe'] for l,x in R if l=='caso']);print('meglio del',100*(cs<st(d)['sharpe']).mean(),'% dei casi; mediana',np.median(cs))
    y=lambda x:((1+x).groupby(x.index.year).prod()-1)*100
    print(pd.DataFrame(dict(strategia=y(d.r),SPY=y(sp.r),BTC=y(b.r),esposizione=100*d.exp.groupby(d.index.year).mean(),commissioni=100*d.fund.groupby(d.index.year).sum(),costi=100*d.cost.groupby(d.index.year).sum())).round(1).to_string())
    print('peggior giorno',d.r.idxmin(),d.r.min());print((pn.sum()*100).sort_values().round(2).iloc[[0,1,2,-3,-2,-1]].to_string())
    # garanzia: rialzo giornaliero del perpetuo sulle monete in portafoglio, in % del capitale
    print('massima perdita giornaliera sul lato venduto, % capitale',100*(H*pr[S0:]).sum(axis=1).max())
