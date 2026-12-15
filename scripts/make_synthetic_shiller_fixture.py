"""Regenerate the synthetic valuation fixture.

    python scripts/make_synthetic_shiller_fixture.py

Monthly data from 1871 in the same layout as Shiller's ie_data.xls. Real earnings,
the price/earnings multiple and inflation are seeded random walks; dividends are
a fixed share of earnings. The multiple has no pull back to an average; the only
built-in link between valuation and later returns is the dividend yield.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from valuation import SYNTHETIC_PATH  # noqa: E402

SEED = 1981
MONTHS = pd.period_range("1871-01", "2025-12", freq="M")


def synthetic_monthly() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    n = len(MONTHS)
    log_earnings = np.cumsum(rng.normal(0.015 / 12, 0.12 / np.sqrt(12), n)) + np.log(0.4)
    log_multiple = np.cumsum(rng.normal(0, 0.07 / np.sqrt(12), n)) + np.log(15)
    log_cpi = np.cumsum(rng.normal(0.02 / 12, 0.01, n)) + np.log(12)
    real_earnings = np.exp(log_earnings)
    cpi = np.exp(log_cpi)
    inflation = cpi / cpi[-1]
    return pd.DataFrame({
        "date": MONTHS.astype(str),
        "price": np.round(real_earnings * np.exp(log_multiple) * inflation, 4),
        "dividend": np.round(0.55 * real_earnings * inflation, 4),
        "earnings": np.round(real_earnings * inflation, 4),
        "cpi": np.round(cpi, 4),
        "source": "synthetic",
        "retrieved": "generated",
    })


if __name__ == "__main__":
    frame = synthetic_monthly()
    frame.to_csv(SYNTHETIC_PATH, index=False)
    print(f"Wrote {len(frame)} synthetic months to {SYNTHETIC_PATH}")
