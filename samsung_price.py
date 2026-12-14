# -*- coding: utf-8 -*-
"""
삼성전자(005930) 일봉 주가를 받아 CSV로 저장/업데이트합니다.

- 데이터 출처: 네이버 금융 차트 API (fchart.stock.naver.com)
- CSV가 없으면 최근 COUNT 거래일을 새로 받아 저장합니다.
- CSV가 있으면 마지막 날짜 이후 데이터만 추가하고, 마지막 날짜 행은 최신 값으로 덮어씁니다.

사용법:
    python samsung_price.py                 # samsung_005930.csv 업데이트
    python samsung_price.py --count 2000    # 처음 받을 거래일 수 지정
"""

import argparse
import csv
import os
import urllib.request
import xml.etree.ElementTree as ET

TICKER = "005930"
DEFAULT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samsung_005930.csv")
COLUMNS = ["date", "open", "high", "low", "close", "volume"]
URL = ("https://fchart.stock.naver.com/sise.nhn"
       "?symbol={ticker}&timeframe=day&count={count}&requestType=0")


def fetch_daily(ticker, count):
    """네이버 차트 API에서 일봉 데이터를 받아 [{date, open, ...}] 리스트로 반환"""
    req = urllib.request.Request(URL.format(ticker=ticker, count=count),
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode("euc-kr", errors="replace")

    rows = []
    for item in ET.fromstring(raw).iter("item"):
        d, o, h, l, c, v = item.get("data").split("|")
        rows.append({
            "date": f"{d[:4]}-{d[4:6]}-{d[6:]}",
            "open": int(o), "high": int(h), "low": int(l),
            "close": int(c), "volume": int(v),
        })
    return rows


def load_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def update(path, count):
    existing = load_csv(path)
    if existing:
        # 마지막 저장일 이후 데이터만 필요하므로 넉넉히 최근 거래일만 요청
        fetched = fetch_daily(TICKER, 500)
    else:
        fetched = fetch_daily(TICKER, count)

    merged = {r["date"]: r for r in existing}
    before = len(merged)
    last_date = existing[-1]["date"] if existing else ""
    for r in fetched:
        if r["date"] >= last_date:   # 마지막 날짜(장중 값일 수 있음)는 최신 값으로 갱신
            merged[r["date"]] = r

    rows = [merged[d] for d in sorted(merged)]
    save_csv(path, rows)
    print(f"저장 완료: {path}")
    print(f"총 {len(rows)}행 (새로 추가 {len(rows) - before}행), 기간 {rows[0]['date']} ~ {rows[-1]['date']}")
    print(f"최근 종가: {rows[-1]['date']} {int(rows[-1]['close']):,}원")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="삼성전자 주가 CSV 업데이트")
    parser.add_argument("--csv", default=DEFAULT_CSV, help="저장할 CSV 경로")
    parser.add_argument("--count", type=int, default=1000, help="CSV가 없을 때 처음 받을 거래일 수")
    args = parser.parse_args()
    update(args.csv, args.count)
