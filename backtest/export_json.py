import pandas as pd, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; o = ROOT/"backtest/output"
code = (ROOT/"backtest/diversified_5.py").read_text()
meta = [{"label":"diversified_5.py","value":code,"type":"code","lang":"python"},
        {"label":"Input","value":"data/adj_close_all.csv (Yahoo Finance 수정종가), data/raw/IRX_tbill_13w.csv"}]
s = pd.read_csv(o/"summary.csv", index_col=0)
rows = [{"strategy":k, "cagr":round(r.CAGR,4), "vol":round(r.Vol,4), "sharpe":round(r.Sharpe,3), "mdd":round(r.MDD,4),
         "calmar":round(r.Calmar,3), "worst_year":round(r["최악연도"],4), "best_year":round(r["최고연도"],4),
         "turnover":round(r["연회전율"],2)} for k, r in s.iterrows()]
json.dump({"rows":rows,"meta":meta}, open(o/"summary.json","w"), ensure_ascii=False)
nav = pd.read_csv(o/"nav.csv", index_col=0, parse_dates=True)
m = nav.resample("ME").last()
dd = (nav/nav.cummax()-1).resample("ME").min()
rows = []
for d in m.index:
    for c in m.columns:
        rows.append({"date":d.strftime("%Y-%m-%d"),"strategy":c,"nav":round(m.at[d,c],4),"drawdown":round(dd.at[d,c],4)})
json.dump({"rows":rows,"meta":meta}, open(o/"nav_monthly.json","w"), ensure_ascii=False)
y = pd.read_csv(o/"yearly.csv", index_col=0)
rows = [{"year":int(yr),"strategy":c,"ret":round(y.at[yr,c],4)} for yr in y.index for c in y.columns]
json.dump({"rows":rows,"meta":meta}, open(o/"yearly.json","w"), ensure_ascii=False)
