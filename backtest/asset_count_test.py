"""자산 수(3~7개)에 따른 성과: 역변동성(63일) + 추세 앙상블(6/8/10/12개월), 월말 리밸런싱, 비용 0.1%.
후보 7개(SPY EFA IEF VNQ GLD UUP DBC)에서 만들 수 있는 모든 조합(k개)을 돌려 분포를 보고,
추천 순서대로 하나씩 더한 경로(SPY IEF GLD -> +EFA -> +VNQ -> +UUP -> +DBC)도 따로 본다."""
import itertools, numpy as np, pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
POOL = ["SPY", "EFA", "IEF", "VNQ", "GLD", "UUP", "DBC"]
PATH = ["SPY", "IEF", "GLD", "EFA", "VNQ", "UUP", "DBC"]
allpx = pd.read_csv(ROOT/"data/adj_close_all.csv", index_col=0, parse_dates=True)
irx = pd.read_csv(ROOT/"data/raw/IRX_tbill_13w.csv", index_col=0, parse_dates=True)["Close"]
idx = allpx[["SPY", "EFA", "IEF", "VNQ", "GLD"]].dropna().index
px_all = allpx.reindex(idx).ffill(limit=5)
cash_r = (irx.reindex(idx).ffill()/100/252).shift(1).fillna(0)
START, COST, SPLIT = pd.Timestamp("2006-12-01"), 0.001, pd.Timestamp("2017-01-01")
month_end = idx.to_series().groupby(idx.to_period("M")).tail(1).index
rebal = [d for d in month_end if START - pd.offsets.MonthEnd(1) <= d < idx[-1]]
RET = px_all[POOL].pct_change(fill_method=None).fillna(0); RET["CASH"] = cash_r
ME = px_all[POOL].loc[month_end]

def run(assets):
    cols = list(assets) + ["CASH"]; ret = RET[cols]; me = ME[list(assets)]
    nav, out, w_cur, turn, cashw = 1.0, [], pd.Series(0.0, index=cols), 0.0, []
    for i, d in enumerate(rebal):
        h = me.loc[:d]; ok = h.tail(13).notna().all(); a = [x for x in assets if ok[x]]
        iv = 1/ret.loc[:d, a].tail(63).std(); w = iv/iv.sum()
        frac = sum((h[a].iloc[-1] > h[a].tail(n).mean()).astype(float) for n in (6, 8, 10, 12))/4
        tgt = (w*frac).reindex(cols).fillna(0.0); tgt["CASH"] = 1 - tgt[list(assets)].sum()
        cashw.append(tgt["CASH"])
        tc = (tgt - w_cur).abs().sum(); turn += tc; nav *= 1 - tc*COST
        end = rebal[i+1] if i+1 < len(rebal) else idx[-1]
        g = (1 + ret.loc[(ret.index > d) & (ret.index <= end)]).cumprod()
        val = (g*tgt).sum(axis=1); out.append(nav*val); nav *= val.iloc[-1]
        w_cur = g.iloc[-1]*tgt/val.iloc[-1]
    s = pd.concat(out); r = s.pct_change().fillna(s.iloc[0]-1)
    yrs = len(r)/252
    return r, turn/yrs, np.mean(cashw), np.mean(np.array(cashw) > 0.99), np.mean(np.array(cashw) < 0.01)

def st(r):
    ex = r - cash_r.reindex(r.index); nav = (1+r).cumprod()
    cagr = nav.iloc[-1]**(252/len(r))-1; mdd = (nav/nav.cummax()-1).min()
    return dict(Sharpe=ex.mean()/ex.std()*np.sqrt(252), CAGR=cagr, Vol=r.std()*np.sqrt(252), MDD=mdd)

rows = []
for k in range(3, 8):
    for combo in itertools.combinations(POOL, k):
        r, t, cw, allcash, fullin = run(combo)
        f, o = st(r), st(r[r.index >= SPLIT])
        rows.append(dict(k=k, assets=" ".join(combo), turnover=t, avg_cash=cw, all_cash=allcash, fully_in=fullin,
                         **f, OOS_Sharpe=o["Sharpe"], path=list(combo) == sorted(PATH[:k], key=PATH.index) or set(combo) == set(PATH[:k])))
res = pd.DataFrame(rows)
res.to_csv(ROOT/"backtest/output/asset_count_test.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 220)
g = res.groupby("k")
summ = pd.DataFrame({"조합수": g.size(), "샤프_중앙": g.Sharpe.median(), "샤프_최저": g.Sharpe.min(), "샤프_최고": g.Sharpe.max(),
                     "후반샤프_중앙": g.OOS_Sharpe.median(), "CAGR_중앙": g.CAGR.median()*100, "변동성_중앙": g.Vol.median()*100,
                     "MDD_중앙": g.MDD.median()*100, "MDD_최악": g.MDD.min()*100, "회전율_중앙": g.turnover.median(),
                     "평균현금%": g.avg_cash.median()*100, "전액현금월%": g.all_cash.median()*100})
print("== 자산 수별 분포 (전 조합) =="); print(summ.round(2).to_string())
p = res[res.path].sort_values("k")
print("\n== 추천 순서대로 추가 =="); print(p[["k", "assets", "Sharpe", "OOS_Sharpe", "CAGR", "Vol", "MDD", "turnover", "avg_cash", "all_cash"]].round(3).to_string(index=False))
print("\n== 크기별 최고/최저 조합 ==")
for k in range(3, 7):
    s = res[res.k == k].sort_values("Sharpe")
    print(k, "최고:", s.iloc[-1].assets, round(s.iloc[-1].Sharpe, 2), "| 최저:", s.iloc[0].assets, round(s.iloc[0].Sharpe, 2))
