"""역변동성 + 추세필터 전략 파라미터 최적화.

파라미터
  vol_lb   : 역변동성 비중 계산용 변동성 기간(거래일)  21, 42, 63, 126, 252
  trend_lb : 추세 판단 기간(개월)                       3, 6, 8, 10, 12
  trend    : 'sma' = 월말가 > N개월 이동평균,  'mom' = N개월 수익률 > 같은 기간 현금 수익률
과최적화 점검
  - 전반기(2006-12~2016-12) 최적값을 후반기(2017-01~2026-12)에 적용
  - 워크포워드: 매년 초, 그때까지의 성과로 샤프 1위 조합을 골라 그 해에 사용
"""
import itertools, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ["SPY", "EFA", "IEF", "VNQ", "GLD"]
START, COST = "2006-12-01", 0.001
px = pd.read_csv(ROOT/"data/adj_close_all.csv", index_col=0, parse_dates=True)[ASSETS].dropna()
irx = pd.read_csv(ROOT/"data/raw/IRX_tbill_13w.csv", index_col=0, parse_dates=True)["Close"]
cash_r = (irx.reindex(px.index).ffill()/100/252).shift(1).fillna(0)
ret = px.pct_change().fillna(0); ret["CASH"] = cash_r
COLS = ASSETS + ["CASH"]
month_end = px.groupby(px.index.to_period("M")).tail(1).index
me_px = px.loc[month_end]
cash_idx = (1+cash_r).cumprod().loc[month_end]
rebal = [d for d in month_end if pd.Timestamp(START) - pd.offsets.MonthEnd(1) <= d < px.index[-1]]
# 월별 보유 구간 미리 계산
seg = []
for i, d in enumerate(rebal):
    end = rebal[i+1] if i+1 < len(rebal) else px.index[-1]
    g = (1 + ret.loc[(ret.index > d) & (ret.index <= end), COLS]).cumprod()
    seg.append(g)

def weights(d, vol_lb, trend_lb, trend):
    iv = 1/ret.loc[:d, ASSETS].tail(vol_lb).std()
    w = iv/iv.sum()
    h = me_px.loc[:d]
    if trend == "sma":
        on = h.iloc[-1] > h.tail(trend_lb).mean()
    else:
        m = h.iloc[-1]/h.iloc[-1-trend_lb] - 1
        c = cash_idx.loc[d]/cash_idx.loc[h.index[-1-trend_lb]] - 1
        on = m > c
    w = (w*on).reindex(COLS).fillna(0.0); w["CASH"] = 1 - w[ASSETS].sum()
    return w

def run(vol_lb, trend_lb, trend):
    nav, out, w_cur, turn = 1.0, [], pd.Series(0.0, index=COLS), 0.0
    for d, g in zip(rebal, seg):
        tgt = weights(d, vol_lb, trend_lb, trend)
        tc = (tgt - w_cur).abs().sum(); turn += tc; nav *= 1 - tc*COST
        val = (g*tgt).sum(axis=1)
        out.append(nav*val); nav *= val.iloc[-1]
        w_cur = g.iloc[-1]*tgt/val.iloc[-1]
    s = pd.concat(out)
    return s, turn/((s.index[-1]-s.index[0]).days/365.25)

def stats(r):
    """r: 일간 수익률"""
    ex = r - cash_r.reindex(r.index)
    nav = (1+r).cumprod()
    yrs = len(r)/252
    cagr = nav.iloc[-1]**(1/yrs)-1
    mdd = (nav/nav.cummax()-1).min()
    return dict(CAGR=cagr, Vol=r.std()*np.sqrt(252), Sharpe=ex.mean()/ex.std()*np.sqrt(252), MDD=mdd, Calmar=cagr/abs(mdd))

grid = list(itertools.product([21, 42, 63, 126, 252], [3, 6, 8, 10, 12], ["sma", "mom"]))
rets, rows = {}, []
SPLIT = pd.Timestamp("2017-01-01")
for p in grid:
    s, t = run(*p)
    r = s.pct_change().fillna(s.iloc[0]-1)
    rets[p] = r
    full, ins, oos = stats(r), stats(r[r.index < SPLIT]), stats(r[r.index >= SPLIT])
    rows.append(dict(vol_lb=p[0], trend_lb=p[1], trend=p[2], turnover=t,
                     **{f"{k}": v for k, v in full.items()},
                     IS_Sharpe=ins["Sharpe"], OOS_Sharpe=oos["Sharpe"], OOS_CAGR=oos["CAGR"], OOS_MDD=oos["MDD"]))
res = pd.DataFrame(rows)

# 워크포워드: 2010년부터 매년 초, 과거 전체(확장 창) 샤프 1위 조합 사용
R = pd.DataFrame({p: rets[p] for p in grid})
wf, picks = [], []
for y in range(2010, 2027):
    past = R[R.index < f"{y}-01-01"]
    ex = past.sub(cash_r.reindex(past.index), axis=0)
    best = (ex.mean()/ex.std()).idxmax()
    picks.append((y, *best))
    wf.append(R.loc[str(y), best])
wf = pd.concat(wf)
base = R[(63, 10, "sma")]
from_2010 = lambda r: r[r.index >= "2010-01-01"]

pd.set_option("display.width", 220)
f = res.copy()
for c in ["CAGR", "Vol", "MDD", "OOS_CAGR", "OOS_MDD"]: f[c] = (f[c]*100).round(1)
for c in ["Sharpe", "Calmar", "IS_Sharpe", "OOS_Sharpe", "turnover"]: f[c] = f[c].round(2)
print("== 전체기간 샤프 상위 10 ==")
print(f.sort_values("Sharpe", ascending=False).head(10).to_string(index=False))
print("\n== 기존 설정 (63일, 10개월, sma) ==")
print(f[(f.vol_lb == 63) & (f.trend_lb == 10) & (f.trend == "sma")].to_string(index=False))
print("\n== 샤프 히트맵 (전체기간) ==")
for t in ["sma", "mom"]:
    print(t); print(res[res.trend == t].pivot(index="vol_lb", columns="trend_lb", values="Sharpe").round(2).to_string())
print("\n== 전체 조합 샤프 분포 ==", res.Sharpe.describe().round(3).to_dict())
best_is = res.sort_values("IS_Sharpe", ascending=False).iloc[0]
print("\n== 전반기 최적 -> 후반기 ==")
print(best_is[["vol_lb", "trend_lb", "trend", "IS_Sharpe", "OOS_Sharpe", "OOS_CAGR", "OOS_MDD"]].to_dict())
print("기존 설정 후반기:", res[(res.vol_lb == 63) & (res.trend_lb == 10) & (res.trend == "sma")][["OOS_Sharpe", "OOS_CAGR", "OOS_MDD"]].round(3).to_dict("records"))
print("후반기 샤프 중앙값(전 조합):", round(res.OOS_Sharpe.median(), 3), "/ IS-OOS 순위상관:", round(res.IS_Sharpe.rank().corr(res.OOS_Sharpe.rank()), 2))
print("\n== 워크포워드 (2010~) vs 기존 설정 ==")
for n, r in [("워크포워드", wf), ("기존 설정", from_2010(base))]:
    print(n, {k: round(v, 3) for k, v in stats(r).items()})
print("연도별 선택:", picks)
out = ROOT/"backtest/output"; res.to_csv(out/"ivt_grid.csv", index=False, encoding="utf-8-sig")
pd.DataFrame(picks, columns=["year", "vol_lb", "trend_lb", "trend"]).to_csv(out/"ivt_walkforward_picks.csv", index=False)
