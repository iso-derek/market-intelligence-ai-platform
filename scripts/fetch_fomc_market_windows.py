"""Rebuild the Market Shock Lab windows from Yahoo Finance adjusted closes.

    python scripts/fetch_fomc_market_windows.py [--output data/runtime/fomc_market_windows.csv]

The output is for personal analysis on this machine. ``data/runtime`` is
git-ignored; do not commit or publish the file, because Yahoo Finance does not
grant redistribution rights for its data.
"""
import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from market_shock import FED_RATE_CHANGES, LOCAL_PATH, build_windows  # noqa: E402

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
HEADERS = {"User-Agent": "Mozilla/5.0 (market-shock-lab research script)"}


def adjusted_closes(symbol: str, start: date, end: date) -> pd.Series:
    params = {
        "period1": int(datetime.combine(start, datetime.min.time(), timezone.utc).timestamp()),
        "period2": int(datetime.combine(end, datetime.min.time(), timezone.utc).timestamp()),
        "interval": "1d", "events": "div,split",
    }
    response = requests.get(CHART_URL.format(symbol=symbol), params=params, headers=HEADERS, timeout=30)
    response.raise_for_status()
    result = response.json()["chart"]["result"][0]
    offset = timedelta(seconds=result["meta"].get("gmtoffset", 0))
    days = [(datetime.fromtimestamp(stamp, timezone.utc) + offset).date() for stamp in result["timestamp"]]
    values = result["indicators"]["adjclose"][0]["adjclose"]
    return pd.Series(values, index=pd.DatetimeIndex(days), name=symbol, dtype=float).dropna()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, default=LOCAL_PATH)
    args = parser.parse_args()
    dates = sorted(date.fromisoformat(day) for day in FED_RATE_CHANGES)
    start, end = dates[0] - timedelta(days=21), dates[-1] + timedelta(days=21)
    prices = pd.concat({"ivv": adjusted_closes("IVV", start, end), "ief": adjusted_closes("IEF", start, end)}, axis=1, join="inner")
    windows = build_windows(prices, "yahoo_adjusted_close", date.today().isoformat())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    windows.to_csv(args.output, index=False)
    print(f"Wrote {len(windows)} rows for {windows.announcement_date.nunique()} announcements to {args.output}")


if __name__ == "__main__":
    main()
