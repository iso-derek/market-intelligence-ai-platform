"""Build a local copy of Robert Shiller's monthly U.S. stock market data.

    pip install xlrd   # reads the .xls format; not needed by the apps themselves
    python scripts/fetch_shiller_data.py [--xls path/to/ie_data.xls]

Without ``--xls`` the script downloads ie_data.xls from https://shillerdata.com/
(confirm the link on that page if it has moved). The result is written to the
git-ignored data/runtime/shiller_monthly.csv for personal analysis. The data page
states no redistribution terms, so do not commit or publish the file.
"""
import argparse
import io
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from valuation import COLUMNS, LOCAL_PATH, shiller_month  # noqa: E402

DOWNLOAD_URL = ("https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/"
                "0d0587e6-7cac-4f90-aca1-314aab25f4ae/ie_data.xls")


def parse_ie_data(raw: bytes) -> pd.DataFrame:
    """Read the 'Data' sheet: Date (YYYY.MM), P, D, E, CPI."""
    sheet = pd.read_excel(io.BytesIO(raw), sheet_name="Data", header=None)
    header = next(i for i, value in enumerate(sheet[0]) if str(value).strip() == "Date")
    body = sheet.iloc[header + 1:, :5]
    body.columns = ["date", "price", "dividend", "earnings", "cpi"]
    body = body[pd.to_numeric(body["date"], errors="coerce").notna()].copy()
    body["date"] = pd.to_numeric(body["date"]).map(shiller_month)
    for column in ["price", "dividend", "earnings", "cpi"]:
        body[column] = pd.to_numeric(body[column], errors="coerce")
    return body.dropna(subset=["price", "cpi"]).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--xls", type=Path, help="Use an ie_data.xls you already downloaded")
    parser.add_argument("--output", type=Path, default=LOCAL_PATH)
    args = parser.parse_args()
    if args.xls:
        raw = args.xls.read_bytes()
    else:
        response = requests.get(DOWNLOAD_URL, timeout=60)
        response.raise_for_status()
        raw = response.content
    frame = parse_ie_data(raw).assign(source="shiller_ie_data", retrieved=date.today().isoformat())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame[COLUMNS].to_csv(args.output, index=False)
    print(f"Wrote {len(frame)} months ({frame.date.iloc[0]} to {frame.date.iloc[-1]}) to {args.output}")


if __name__ == "__main__":
    main()
