"""Regenerate the synthetic Market Shock Lab fixture.

    python scripts/make_synthetic_fomc_fixture.py

Announcement dates and rate changes are the Fed's. Trading sessions are U.S.
weekdays without NYSE holidays. Prices are seeded random walks with no built-in
announcement effect, so the fixture exercises the mechanics without real data.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
                                    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday)
from pandas.tseries.offsets import CustomBusinessDay

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from market_shock import FED_RATE_CHANGES, SYNTHETIC_PATH, build_windows  # noqa: E402

SEED = 252
DAILY_VOLATILITY = {"ivv": 0.010, "ief": 0.005}


class NyseCalendar(AbstractHolidayCalendar):
    rules = [
        Holiday("New Year's Day", month=1, day=1, observance=nearest_workday), USMartinLutherKingJr, USPresidentsDay,
        GoodFriday, USMemorialDay, Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


def synthetic_prices() -> pd.DataFrame:
    sessions = pd.date_range("2022-02-01", "2026-01-15", freq=CustomBusinessDay(calendar=NyseCalendar()))
    rng = np.random.default_rng(SEED)
    returns = {asset: rng.normal(0, vol, len(sessions)) for asset, vol in DAILY_VOLATILITY.items()}
    return pd.DataFrame({asset: 100 * np.exp(np.cumsum(values)) for asset, values in returns.items()}, index=sessions)


if __name__ == "__main__":
    fixture = build_windows(synthetic_prices(), "synthetic", "generated", FED_RATE_CHANGES)
    fixture.to_csv(SYNTHETIC_PATH, index=False)
    print(f"Wrote {len(fixture)} synthetic rows to {SYNTHETIC_PATH}")
