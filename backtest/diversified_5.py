"""대표 5개 자산 분산투자 전략 20년 백테스트.

자산: SPY(미국주식), EFA(선진국주식), IEF(미국 중기국채), VNQ(미국 리츠), GLD(금)
리밸런싱: 월말 종가에서 신호 계산 -> 다음 달 보유 (룩어헤드 없음), 월중에는 비중이 가격 따라 표류
비용: 매매회전율 1당 0.10% (편도)
현금: 미국 3개월 국채(^IRX) 일할 수익
"""
import numpy as np, pandas as pd, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ["SPY", "EFA", "IEF", "VNQ", "GLD"]
START, COST = "2006-12-01", 0.001

px = pd.read_csv(ROOT/"data/adj_close_all.csv", index_col=0, parse_dates=True)[ASSETS].dropna()
irx = pd.read_csv(ROOT/"data/raw/IRX_tbill_13w.csv", index_col=0, parse_dates=True)["Close"]
cash_r = (irx.reindex(px.index).ffill() / 100 / 252).shift(1).fillna(0)
ret = px.pct_change().fillna(0)
ret["CASH"] = cash_r
month_end = px.groupby(px.index.to_period("M")).tail(1).index
me_px = px.loc[month_end]

def w_fixed(w):
    return lambda d: pd.Series(w)

def w_equal(d):
    return pd.Series(1/len(ASSETS), index=ASSETS)

def w_invvol(d):
    vol = ret.loc[:d, ASSETS].tail(63).std()
    iv = 1/vol
    return iv/iv.sum()

def w_sma10(d):  # 아이비 포트폴리오: 10개월 이동평균 위일 때만 보유, 아니면 그 몫은 현금
    hist = me_px.loc[:d].tail(10)
    on = me_px.loc[d] > hist.mean()
    w = pd.Series(0.2, index=ASSETS) * on
    w["CASH"] = 1 - w.sum()
    return w

def w_mom_top3(d):  # 12-1개월 모멘텀 상위 3개, 절대모멘텀(>현금) 아니면 현금
    h = me_px.loc[:d]
    if len(h) < 13: return None
    m = h.iloc[-1]/h.iloc[-13] - 1
    tb = (1 + cash_r.loc[h.index[-13]:d]).prod() - 1
    top = m.sort_values(ascending=False).head(3)
    w = pd.Series(0.0, index=ASSETS + ["CASH"])
    for a, v in top.items():
        w[a if v > tb else "CASH"] += 1/3
    return w

def w_invvol_trend(d):  # 역변동성 비중 + 10개월 추세 필터
    w = w_invvol(d)
    on = me_px.loc[d] > me_px.loc[:d].tail(10).mean()
    w = w * on
    w["CASH"] = 1 - w.sum()
    return w

STRATS = {
    "SPY 단독": w_fixed({"SPY": 1.0}),
    "60/40 (SPY/IEF)": w_fixed({"SPY": .6, "IEF": .4}),
    "동일비중 5자산": w_equal,
    "역변동성 5자산": w_invvol,
    "추세필터 (10개월 이평)": w_sma10,
    "모멘텀 상위3 + 절대모멘텀": w_mom_top3,
    "역변동성 + 추세필터": w_invvol_trend,
}

def run(fn):
    cols = ASSETS + ["CASH"]
    rebal = [d for d in month_end if d >= pd.Timestamp(START) - pd.offsets.MonthEnd(1)]
    rebal = [d for d in rebal if d < px.index[-1]]
    nav, out, w_cur, turn = 1.0, [], pd.Series(0.0, index=cols), 0.0
    for i, d in enumerate(rebal):
        tgt = fn(d).reindex(cols).fillna(0.0)
        tc = (tgt - w_cur).abs().sum()
        turn += tc
        nav *= 1 - tc*COST
        end = rebal[i+1] if i+1 < len(rebal) else px.index[-1]
        r = ret.loc[(ret.index > d) & (ret.index <= end), cols]
        growth = (1 + r).cumprod()
        val = (growth * tgt).sum(axis=1)
        out.append(nav * val)
        nav *= val.iloc[-1]
        w_cur = (growth.iloc[-1]*tgt)/val.iloc[-1]
    s = pd.concat(out)
    years = (s.index[-1]-s.index[0]).days/365.25
    return s, turn/years

def stats(s, turn):
    r = s.pct_change().dropna()
    ex = r - cash_r.reindex(r.index)
    yrs = (s.index[-1]-s.index[0]).days/365.25
    cagr = (s.iloc[-1]/1)**(1/yrs)-1
    dd = s/s.cummax()-1
    yearly = s.resample("YE").last().pct_change()
    yearly.iloc[0] = s.resample("YE").last().iloc[0]/1-1
    return dict(CAGR=cagr, Vol=r.std()*np.sqrt(252), Sharpe=ex.mean()/ex.std()*np.sqrt(252),
                MDD=dd.min(), Calmar=cagr/abs(dd.min()), 최악연도=yearly.min(),
                최고연도=yearly.max(), 연회전율=turn), yearly, dd

res, curves, years_tbl, dds = {}, {}, {}, {}
for k, fn in STRATS.items():
    s, t = run(fn)
    st, y, dd = stats(s, t)
    res[k], curves[k], years_tbl[k], dds[k] = st, s, y, dd

tbl = pd.DataFrame(res).T
pd.set_option("display.width", 200)
fmt = tbl.copy()
for c in ["CAGR","Vol","MDD","최악연도","최고연도"]: fmt[c] = (fmt[c]*100).map("{:.1f}%".format)
for c in ["Sharpe","Calmar","연회전율"]: fmt[c] = fmt[c].map("{:.2f}".format)
print(f"기간: {curves['SPY 단독'].index[0].date()} ~ {curves['SPY 단독'].index[-1].date()}")
print(fmt.to_string())
yt = pd.DataFrame(years_tbl); yt.index = yt.index.year
print((yt*100).round(1).to_string())

outdir = ROOT/"backtest/output"; outdir.mkdir(exist_ok=True)
tbl.to_csv(outdir/"summary.csv", encoding="utf-8-sig")
pd.DataFrame(curves).to_csv(outdir/"nav.csv", encoding="utf-8-sig")
yt.to_csv(outdir/"yearly.csv", encoding="utf-8-sig")
pd.DataFrame(dds).to_csv(outdir/"drawdown.csv", encoding="utf-8-sig")
