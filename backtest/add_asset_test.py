"""5자산(SPY EFA IEF VNQ GLD)에 후보 1개씩 추가했을 때의 효과.
- 상관: 2007-2026 월간 수익률 기준, 기존 5자산 동일비중 포트폴리오와의 상관
- 전략: 역변동성(63일) + 추세 앙상블(6/8/10/12개월 이평), 월말 리밸런싱, 비용 0.1%
- 후보 상장일이 늦으면 데이터가 생긴 뒤 12개월이 지나서부터 편입 대상
"""
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = ["SPY", "EFA", "IEF", "VNQ", "GLD"]
CANDS = ["EEM", "EWY", "EWJ", "TLT", "SHY", "TIP", "LQD", "HYG", "EMB", "BWX", "DBC", "DBA", "SLV", "USO", "UUP", "FXY", "FXF", "BTC-USD"]
allpx = pd.read_csv(ROOT/"data/adj_close_all.csv", index_col=0, parse_dates=True)
irx = pd.read_csv(ROOT/"data/raw/IRX_tbill_13w.csv", index_col=0, parse_dates=True)["Close"]
idx = allpx[BASE].dropna().index  # 미국 거래일 기준
px_all = allpx.reindex(idx).ffill(limit=5)
cash_r = (irx.reindex(idx).ffill()/100/252).shift(1).fillna(0)
START, COST, SPLIT = pd.Timestamp("2006-12-01"), 0.001, pd.Timestamp("2017-01-01")
month_end = idx.to_series().groupby(idx.to_period("M")).tail(1).index
rebal = [d for d in month_end if START - pd.offsets.MonthEnd(1) <= d < idx[-1]]

def run(assets):
    px = px_all[assets]; ret = px.pct_change(fill_method=None).fillna(0); ret["CASH"] = cash_r
    cols = assets + ["CASH"]; me = px.loc[month_end]
    nav, out, w_cur = 1.0, [], pd.Series(0.0, index=cols)
    for i, d in enumerate(rebal):
        h = me.loc[:d]
        ok = h.tail(13).notna().all()  # 최소 12개월 이력
        a = [x for x in assets if ok[x]]
        iv = 1/ret.loc[:d, a].tail(63).std(); w = iv/iv.sum()
        frac = sum((h[a].iloc[-1] > h[a].tail(n).mean()).astype(float) for n in (6, 8, 10, 12))/4
        tgt = (w*frac).reindex(cols).fillna(0.0); tgt["CASH"] = 1 - tgt[assets].sum()
        tc = (tgt - w_cur).abs().sum(); nav *= 1 - tc*COST
        end = rebal[i+1] if i+1 < len(rebal) else idx[-1]
        g = (1 + ret.loc[(ret.index > d) & (ret.index <= end), cols]).cumprod()
        val = (g*tgt).sum(axis=1); out.append(nav*val); nav *= val.iloc[-1]
        w_cur = g.iloc[-1]*tgt/val.iloc[-1]
    s = pd.concat(out); return s.pct_change().fillna(s.iloc[0]-1)

def st(r):
    ex = r - cash_r.reindex(r.index); nav = (1+r).cumprod()
    return dict(Sharpe=ex.mean()/ex.std()*np.sqrt(252), CAGR=nav.iloc[-1]**(252/len(r))-1, MDD=(nav/nav.cummax()-1).min())

mret = allpx.resample("ME").last().pct_change(fill_method=None).loc["2007":]
base_port = mret[BASE].mean(axis=1)
b = run(BASE); bf, bo = st(b), st(b[b.index >= SPLIT])
rows = [dict(asset="(기존 5자산)", corr=np.nan, Sharpe=bf["Sharpe"], CAGR=bf["CAGR"], MDD=bf["MDD"], OOS_Sharpe=bo["Sharpe"])]
for c in CANDS:
    r = run(BASE + [c]); f, o = st(r), st(r[r.index >= SPLIT])
    rows.append(dict(asset=c, corr=mret[c].corr(base_port), Sharpe=f["Sharpe"], CAGR=f["CAGR"], MDD=f["MDD"], OOS_Sharpe=o["Sharpe"]))
res = pd.DataFrame(rows)
res["dSharpe"] = res.Sharpe - bf["Sharpe"]; res["dOOS"] = res.OOS_Sharpe - bo["Sharpe"]
out = res.copy()
for c in ["CAGR", "MDD"]: out[c] = (out[c]*100).round(1)
for c in ["corr", "Sharpe", "OOS_Sharpe", "dSharpe", "dOOS"]: out[c] = out[c].round(2)
print(out.sort_values("dSharpe", ascending=False).to_string(index=False))
res.to_csv(ROOT/"backtest/output/add_asset_test.csv", index=False, encoding="utf-8-sig")
