"""Trading-session returns around U.S. monetary policy announcements.

The committed fixture holds synthetic prices on real Fed announcement dates so
the lab runs offline without redistributing vendor data. ``scripts/
fetch_fomc_market_windows.py`` rebuilds the windows from Yahoo Finance adjusted
closes into the git-ignored ``data/runtime`` folder for local, personal use.
Every result names the data it was calculated from.
"""
import os
from functools import lru_cache
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_PATH = ROOT / "data" / "fixtures" / "fomc_market_windows_synthetic.csv"
LOCAL_PATH = ROOT / "data" / "runtime" / "fomc_market_windows.csv"
DATA_ENV = "MARKET_SHOCK_DATA"

DEFAULT_ANNOUNCEMENT = "2024-09-18"
MAX_WINDOW = 5
ASSETS = {"ivv": "U.S. stocks (IVV)", "ief": "7–10 year Treasuries (IEF)"}
COLUMNS = ["announcement_date", "change_bps", "session", "trading_date", "ivv_index", "ief_index", "source", "retrieved"]

# Federal funds target range changes announced 2022–2025 (basis points).
# Source: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
FED_RATE_CHANGES = {
    "2022-03-16": 25, "2022-05-04": 50, "2022-06-15": 75, "2022-07-27": 75,
    "2022-09-21": 75, "2022-11-02": 75, "2022-12-14": 50, "2023-02-01": 25,
    "2023-03-22": 25, "2023-05-03": 25, "2023-07-26": 25, "2024-09-18": -50,
    "2024-11-07": -25, "2024-12-18": -25, "2025-09-17": -25, "2025-10-29": -25,
    "2025-12-10": -25,
}

FED_SOURCE = {"label": "Fed meeting calendar and statements", "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"}
DATA_SOURCES = {
    "synthetic": {
        "label": "Synthetic demonstration prices",
        "synthetic": True,
        "notice": (
            "Synthetic prices: the dates and rate changes are real, but the ETF paths are seeded random walks "
            "with no built-in Fed effect. Use them to check the mechanics, not to draw market conclusions. "
            "Run scripts/fetch_fomc_market_windows.py to rebuild the windows from market data on your machine."
        ),
        "sources": [FED_SOURCE],
    },
    "yahoo_adjusted_close": {
        "label": "Yahoo Finance adjusted closes (local copy)",
        "synthetic": False,
        "notice": (
            "Market data fetched on this machine for personal analysis. It is stored in data/runtime, "
            "which git ignores, and is not redistributed with the project."
        ),
        "sources": [
            FED_SOURCE,
            {"label": "IVV adjusted-close history", "url": "https://finance.yahoo.com/quote/IVV/history/"},
            {"label": "IEF adjusted-close history", "url": "https://finance.yahoo.com/quote/IEF/history/"},
        ],
    },
}
SCOPE = "U.S. Fed rate changes announced from 2022 through 2025. IVV and IEF are ETF proxies for stocks and Treasury bonds."
METHOD = (
    "Day 0 is the Fed announcement session. Both series use the prior close (day −1) as 0%. "
    "Returns use adjusted closes and include price moves from expectations, Fed guidance, and other news. "
    "The medians describe this sample only."
)


def data_path() -> Path:
    """The CSV in use: an explicit override, else a local market copy, else the synthetic fixture."""
    override = os.environ.get(DATA_ENV)
    if override:
        return Path(override)
    return LOCAL_PATH if LOCAL_PATH.exists() else SYNTHETIC_PATH


def build_windows(prices: pd.DataFrame, source: str, retrieved: str, events: dict[str, int] = FED_RATE_CHANGES) -> pd.DataFrame:
    """Cut ±MAX_WINDOW trading sessions around each announcement, indexed to 100 on the first session.

    ``prices`` has a daily DatetimeIndex of trading sessions and ``ivv``/``ief`` adjusted closes.
    """
    if source not in DATA_SOURCES:
        raise ValueError(f"Unknown data source: {source}")
    prices = prices[["ivv", "ief"]].dropna().sort_index()
    sessions = prices.index.normalize()
    rows = []
    for announcement, bps in events.items():
        matches = np.flatnonzero(sessions == pd.Timestamp(announcement))
        if len(matches) != 1:
            raise ValueError(f"{announcement} is not a trading session in the price data.")
        at = int(matches[0])
        if at < MAX_WINDOW or at + MAX_WINDOW >= len(prices):
            raise ValueError(f"Not enough sessions around {announcement}.")
        window = prices.iloc[at - MAX_WINDOW: at + MAX_WINDOW + 1]
        indexed = window.div(window.iloc[0]).mul(100)
        for session, (stamp, row) in zip(range(-MAX_WINDOW, MAX_WINDOW + 1), indexed.iterrows(), strict=True):
            rows.append({
                "announcement_date": announcement, "change_bps": bps, "session": session,
                "trading_date": stamp.strftime("%Y-%m-%d"),
                "ivv_index": round(float(row.ivv), 8), "ief_index": round(float(row.ief), 8),
                "source": source, "retrieved": retrieved,
            })
    return pd.DataFrame(rows, columns=COLUMNS)


@lru_cache(maxsize=4)
def _load(path: str) -> tuple[dict, dict]:
    data = pd.read_csv(path, dtype={"announcement_date": str, "trading_date": str, "source": str, "retrieved": str})
    missing = set(COLUMNS) - set(data.columns)
    if missing:
        raise ValueError(f"Market shock data is missing columns: {sorted(missing)}")
    sources = data["source"].unique()
    if len(sources) != 1 or sources[0] not in DATA_SOURCES:
        raise ValueError("Market shock data must come from one known source.")
    windows = {}
    for announcement, group in data.groupby("announcement_date", sort=False):
        sessions = group.set_index("session").sort_index()
        prices = sessions[["ivv_index", "ief_index"]].rename(columns={"ivv_index": "ivv", "ief_index": "ief"})
        if (
            list(sessions.index) != list(range(-MAX_WINDOW, MAX_WINDOW + 1))
            or sessions.at[0, "trading_date"] != announcement
            or not sessions["trading_date"].is_monotonic_increasing
            or not sessions["trading_date"].is_unique
            or sessions["change_bps"].nunique(dropna=False) != 1
            or not np.isfinite(prices.to_numpy()).all()
            or not prices.gt(0).all().all()
        ):
            raise ValueError(f"Incomplete market data around the {announcement} announcement.")
        bps = int(sessions.at[0, "change_bps"])
        if bps == 0:
            raise ValueError(f"The {announcement} announcement did not change rates.")
        returns = prices.div(prices.loc[-1]).sub(1)
        points = returns.assign(date=sessions["trading_date"]).to_dict(orient="index")
        windows[announcement] = (bps, points)
    info = {"kind": sources[0], "retrieved": str(data["retrieved"].iloc[0]), "file": Path(path).name,
            **{key: value for key, value in DATA_SOURCES[sources[0]].items() if key != "sources"}}
    return windows, info


def _windows() -> tuple[dict, dict]:
    return _load(str(data_path()))


def market_shock_events() -> list[dict]:
    windows, _ = _windows()
    return [{"date": day, "change_bps": windows[day][0]} for day in sorted(windows, reverse=True)]


def market_shock(announcement: str = DEFAULT_ANNOUNCEMENT, window: int = MAX_WINDOW) -> dict:
    """Compare adjusted ETF returns and hike/cut group medians over the same window."""
    if not 1 <= window <= MAX_WINDOW:
        raise ValueError(f"Choose a window between 1 and {MAX_WINDOW} trading sessions.")
    windows, info = _windows()
    if announcement not in windows:
        raise ValueError("Choose one of the listed Fed announcements.")

    bps, points = windows[announcement]
    groups = {"Rate hikes": [], "Rate cuts": []}
    for move, observations in windows.values():
        groups["Rate hikes" if move > 0 else "Rate cuts"].append(observations)

    comparison = [
        {
            "label": label, "count": len(observations),
            "announcement": {asset: median(event[0][asset] for event in observations) for asset in ASSETS},
            "through_window": {asset: median(event[window][asset] for event in observations) for asset in ASSETS},
        }
        for label, observations in groups.items()
    ]
    return {
        "event": {
            "date": announcement, "change_bps": bps,
            "url": f"https://www.federalreserve.gov/newsevents/pressreleases/monetary{announcement.replace('-', '')}a.htm",
        },
        "events": market_shock_events(),
        "assets": ASSETS,
        "window": window,
        "max_window": MAX_WINDOW,
        "points": [{"session": day, **points[day]} for day in range(-window, window + 1)],
        "comparison": comparison,
        "data": info,
        "scope": SCOPE,
        "method": METHOD,
        "sources": DATA_SOURCES[info["kind"]]["sources"],
    }
