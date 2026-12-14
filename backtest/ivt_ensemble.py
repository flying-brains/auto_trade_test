"""역변동성(63일) + 추세 앙상블(6/8/10/12개월 이동평균 신호의 평균만큼 보유) 검증."""
import sys
from pathlib import Path
src=open(Path(__file__).with_name("optimize_ivt.py")).read().split("grid = list")[0]
__file__ = str(Path(__file__).with_name("optimize_ivt.py")); exec(src)
def w_ens(d, vol_lb=63, lbs=(6,8,10,12)):
    iv=1/ret.loc[:d,ASSETS].tail(vol_lb).std(); w=iv/iv.sum()
    h=me_px.loc[:d]; frac=sum((h.iloc[-1]>h.tail(n).mean()).astype(float) for n in lbs)/len(lbs)
    w=(w*frac).reindex(COLS).fillna(0.0); w["CASH"]=1-w[ASSETS].sum(); return w
weights=lambda d,*a: w_ens(d)
s,t=run(0,0,0); r=s.pct_change().fillna(s.iloc[0]-1)
SPLIT=pd.Timestamp("2017-01-01")
for n,x in [("전체",r),("전반기",r[r.index<SPLIT]),("후반기",r[r.index>=SPLIT]),("2010~",r[r.index>="2010-01-01"])]:
    print(n,{k:round(v,3) for k,v in stats(x).items()})
print("turnover",round(t,2))
