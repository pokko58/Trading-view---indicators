import io,re,sys,zipfile,pathlib,urllib.parse,requests,pandas as pd
from concurrent.futures import ThreadPoolExecutor
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision";O=pathlib.Path(sys.argv[1]);FINE=sys.argv[2] if len(sys.argv)>2 else "2024-10"  # ultimo mese, es. 2024-10
S=requests.Session();S.mount("https://",requests.adapters.HTTPAdapter(pool_maxsize=64,max_retries=5))
def g(u):
    r=S.get(u,timeout=60);r.raise_for_status();return r.content
def ls(p,d=""):
    m,o="",[]
    while 1:
        x=g(f"{B}?"+urllib.parse.urlencode(dict(prefix=p,delimiter=d,marker=m))).decode();v=re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>" if d else r"<Key>(.*?)</Key>",x);o+=v
        if "<IsTruncated>true" not in x or not v:return o
        m=v[-1]
def get(a):
    kind,s,path,cols=a;f=O/kind/f"{s}.pkl"
    if f.exists():return
    P=[]
    for k in ls(path):
        m=re.search(r"(\d{4}-\d\d)\.zip$",k)
        if not m or m[1]>FINE:continue
        z=zipfile.ZipFile(io.BytesIO(g(f"{B}/{urllib.parse.quote(k)}")));d=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=list(cols));P.append(d[pd.to_numeric(d[0],errors="coerce").notna()].astype(float))
    d=pd.concat(P).rename(columns=cols) if P else pd.DataFrame(columns=list(cols.values()))
    d["t"]=pd.to_datetime(d.t.where(d.t<1e14,d.t/1000),unit="ms");d.drop_duplicates("t").set_index("t").sort_index().to_pickle(f)
def spot(s): return re.sub(r"^(1000000|1000|1M)(?=[A-Z])","",s)
if __name__=="__main__":
    for k in("perp","fund","spot"):(O/k).mkdir(parents=True,exist_ok=True)
    F="data/futures/um/monthly/";K={0:"t",4:"close",7:"qvol"}
    sy=[p.split("/")[-2] for p in ls(F+"fundingRate/","/")];sy=[s for s in sy if s.endswith("USDT")]
    sp={p.split("/")[-2] for p in ls("data/spot/monthly/klines/","/")};sy=[s for s in sy if spot(s) in sp];print(len(sy))
    with ThreadPoolExecutor(64) as ex:
        list(ex.map(get,[("perp",s,f"{F}klines/{s}/1d/",K) for s in sy]))
        q=pd.DataFrame({s:pd.read_pickle(O/"perp"/f"{s}.pkl").qvol for s in sy}).rolling(30,min_periods=30).mean()
        ok=q.columns[(q.rank(axis=1,ascending=False)<=35).any()];print(len(ok),"mai tra i primi 35")
        list(ex.map(get,[("fund",s,f"{F}fundingRate/{s}/",{0:"t",2:"rate"}) for s in ok]+[("spot",spot(s),f"data/spot/monthly/klines/{spot(s)}/1d/",K) for s in ok]))
