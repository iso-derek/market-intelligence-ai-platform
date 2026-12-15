"""Shiller-style valuation study: a dividend present-value illustration and CAPE vs later returns.

Data contract (monthly CSV): ``date`` (YYYY-MM), nominal ``price``, annualised
``dividend`` and ``earnings`` rates, ``cpi``, plus ``source`` and ``retrieved``.
This matches the layout of Robert Shiller's ``ie_data.xls``. The committed
fixture is synthetic; ``scripts/fetch_shiller_data.py`` builds a local copy of
Shiller's data in the git-ignored ``data/runtime`` folder. Every result names
the data it used.
"""
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_PATH = ROOT / "data" / "fixtures" / "shiller_monthly_synthetic.csv"
LOCAL_PATH = ROOT / "data" / "runtime" / "shiller_monthly.csv"
DATA_ENV = "SHILLER_DATA"
COLUMNS = ["date", "price", "dividend", "earnings", "cpi", "source", "retrieved"]
CAPE_YEARS = 10
HORIZON_YEARS = 10

SHILLER_PAGE = {"label": "Robert J. Shiller, online data (ie_data.xls)", "url": "https://shillerdata.com/"}
DATA_SOURCES = {
    "synthetic": {
        "label": "Synthetic demonstration data",
        "synthetic": True,
        "notice": (
            "Synthetic data: earnings, the price/earnings multiple and inflation are seeded random walks, and dividends "
            "are a fixed share of earnings. The multiple has no pull back to an average. The one built-in link between "
            "valuation and later returns is the dividend yield: a high multiple means a low yield. Use it to check the "
            "mechanics, not to draw market conclusions. Run scripts/fetch_shiller_data.py to analyse Shiller's data "
            "on your machine."
        ),
        "sources": [],
    },
    "shiller_ie_data": {
        "label": "Robert J. Shiller's U.S. stock market data (local copy)",
        "synthetic": False,
        "notice": (
            "Downloaded on this machine from Shiller's data page for personal analysis. The page states no "
            "redistribution terms, so the file stays in data/runtime, which git ignores. Prices are monthly averages "
            "of daily S&P Composite closes; dividends and earnings are S&P four-quarter totals (Cowles before 1926); "
            "CPI is from the BLS (spliced before 1913)."
        ),
        "sources": [SHILLER_PAGE],
    },
}

PV_ASSUMPTIONS = (
    "Hindsight illustration, not a forecast. The present-value price for each January discounts the real dividends "
    "that were actually paid afterwards, at one constant real discount rate equal to the sample's average real total "
    "return. Dividends arrive at each year end. The last January's actual price stands in for all dividends after the "
    "sample ends, so the final years depend heavily on that terminal value. Following Shiller (1981), if prices were "
    "the best forecast of this present value, they should move less than it does."
)
CAPE_METHOD = (
    "CAPE is the real price divided by the average real earnings of the previous 10 years. The later return is the "
    "annualised real total return over the next 10 years, with dividends reinvested monthly. Each month starts a new "
    "10-year window, so consecutive windows share up to 119 months of returns and are far from independent. The "
    "slope's confidence interval uses Newey–West standard errors with 119 lags to allow for that overlap; the "
    "non-overlapping check keeps one window per decade. CAPE moves slowly and the sample holds few independent "
    "decades, so even these intervals can overstate the evidence; regressions on persistent valuation ratios are "
    "known to be biased in small samples (Stambaugh 1999)."
)


def shiller_month(value: float) -> str:
    """Convert Shiller's YYYY.MM decimal dates to YYYY-MM (1871.1 is October 1871, not January)."""
    text = f"{float(value):.2f}"
    month = int(text[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"Not a Shiller month: {value}")
    return f"{text[:4]}-{month:02d}"


def data_path() -> Path:
    override = os.environ.get(DATA_ENV)
    if override:
        return Path(override)
    return LOCAL_PATH if LOCAL_PATH.exists() else SYNTHETIC_PATH


@lru_cache(maxsize=4)
def _load(path: str) -> tuple[pd.DataFrame, dict]:
    frame = pd.read_csv(path, dtype={"date": str, "source": str, "retrieved": str})
    missing = set(COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Valuation data is missing columns: {sorted(missing)}")
    sources = frame["source"].unique()
    if len(sources) != 1 or sources[0] not in DATA_SOURCES:
        raise ValueError("Valuation data must come from one known source.")
    frame["date"] = pd.PeriodIndex(frame["date"], freq="M")
    frame = frame.sort_values("date").reset_index(drop=True)
    if frame["date"].duplicated().any() or (frame["date"].diff().dropna() != pd.offsets.MonthEnd(1)).any():
        raise ValueError("Valuation data must hold consecutive, unique months.")
    numeric = ["price", "dividend", "earnings", "cpi"]
    frame[numeric] = frame[numeric].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(frame[["price", "cpi"]].to_numpy()).all() or (frame[["price", "cpi"]] <= 0).any().any():
        raise ValueError("Price and CPI must be positive for every month.")
    deflator = frame["cpi"].iloc[-1] / frame["cpi"]
    frame["real_price"] = frame["price"] * deflator
    frame["real_dividend"] = frame["dividend"] * deflator
    frame["real_earnings"] = frame["earnings"] * deflator
    info = {"kind": sources[0], "retrieved": str(frame["retrieved"].iloc[0]),
            "first_month": str(frame["date"].iloc[0]), "last_month": str(frame["date"].iloc[-1]),
            "cpi_base": str(frame["date"].iloc[-1]),
            **{key: value for key, value in DATA_SOURCES[sources[0]].items() if key != "sources"}}
    return frame, info


def load(path: Path | None = None) -> tuple[pd.DataFrame, dict]:
    frame, info = _load(str(path or data_path()))
    return frame.copy(), info


def _total_return_index(frame: pd.DataFrame) -> pd.Series:
    """Real total return index: next month's price plus one month of the annual dividend rate."""
    gross = (frame["real_price"].shift(-1) + frame["real_dividend"] / 12) / frame["real_price"]
    return pd.concat([pd.Series([1.0]), gross.iloc[:-1].cumprod()], ignore_index=True).set_axis(frame.index)


def dividend_present_value(frame: pd.DataFrame, discount_rate: float | None = None) -> dict:
    """Ex-post rational price: actual real dividends discounted at a constant real rate (Shiller 1981)."""
    usable = frame.dropna(subset=["real_dividend"])
    years = usable.assign(year=usable["date"].dt.year)
    complete = years.groupby("year").filter(lambda group: len(group) == 12)
    annual = complete.groupby("year").agg(dividend=("real_dividend", lambda values: values.sum() / 12))
    january = complete[complete["date"].dt.month == 1].set_index("year")["real_price"]
    annual = annual.join(january.rename("price"), how="inner")
    if len(annual) < 30:
        raise ValueError("The present-value illustration needs at least 30 complete years.")
    if discount_rate is None:
        start, end = annual.index[0], annual.index[-1]
        index = _total_return_index(complete.reset_index(drop=True))
        january_index = index[complete.reset_index(drop=True)["date"].dt.month.eq(1).to_numpy()].to_numpy()
        discount_rate = float((january_index[-1] / january_index[0]) ** (1 / (end - start)) - 1)
    if not -0.5 < discount_rate < 1:
        raise ValueError("The real discount rate must lie between -50% and 100%.")
    present = np.empty(len(annual))
    present[-1] = annual["price"].iloc[-1]  # terminal value: the last actual price
    for i in range(len(annual) - 2, -1, -1):
        present[i] = (present[i + 1] + annual["dividend"].iloc[i]) / (1 + discount_rate)
    annual["present_value"] = present
    changes = np.log(annual[["price", "present_value"]]).diff().dropna()
    return {
        "discount_rate": discount_rate,
        "years": int(len(annual)),
        "first_year": int(annual.index[0]), "last_year": int(annual.index[-1]),
        "volatility": {"price": float(changes["price"].std(ddof=1)), "present_value": float(changes["present_value"].std(ddof=1))},
        "series": [{"year": int(year), "price": float(row.price), "present_value": float(row.present_value)}
                   for year, row in annual.iterrows()],
        "assumptions": PV_ASSUMPTIONS,
    }


def newey_west_ols(x: np.ndarray, y: np.ndarray, lags: int) -> dict:
    """OLS of y on [1, x] with Newey–West (Bartlett) HAC standard errors."""
    design = np.column_stack([np.ones_like(x), x])
    inverse = np.linalg.inv(design.T @ design)
    beta = inverse @ design.T @ y
    scores = design * (y - design @ beta)[:, None]
    meat = scores.T @ scores
    for lag in range(1, min(lags, len(y) - 1) + 1):
        weight = 1 - lag / (lags + 1)
        cross = scores[lag:].T @ scores[:-lag]
        meat += weight * (cross + cross.T)
    covariance = inverse @ meat @ inverse
    return {"intercept": float(beta[0]), "slope": float(beta[1]), "slope_se": float(np.sqrt(covariance[1, 1]))}


def cape_study(frame: pd.DataFrame, horizon_years: int = HORIZON_YEARS) -> dict:
    """CAPE against the subsequent annualised real total return, with overlap-aware uncertainty."""
    months = horizon_years * 12
    data = frame.reset_index(drop=True)
    average_earnings = data["real_earnings"].rolling(CAPE_YEARS * 12, min_periods=CAPE_YEARS * 12).mean()
    data["cape"] = data["real_price"] / average_earnings
    index = _total_return_index(data.dropna(subset=["real_dividend"]).reset_index(drop=True))
    data["future_return"] = np.nan
    usable = data["real_dividend"].notna().to_numpy()
    aligned = pd.Series(np.nan, index=data.index)
    aligned[usable] = index.to_numpy()
    data["future_return"] = (aligned.shift(-months) / aligned) ** (1 / horizon_years) - 1
    sample = data.dropna(subset=["cape", "future_return"])
    sample = sample[sample["cape"] > 0]
    if len(sample) < 3 * months:
        raise ValueError("The CAPE study needs at least three non-overlapping return windows.")

    x, y = np.log(sample["cape"].to_numpy()), sample["future_return"].to_numpy()
    fit = newey_west_ols(x, y, lags=months - 1)
    z = norm.ppf(0.975)
    fit["slope_low"], fit["slope_high"] = float(fit["slope"] - z * fit["slope_se"]), float(fit["slope"] + z * fit["slope_se"])
    fit["r_squared"] = float(np.corrcoef(x, y)[0, 1] ** 2)

    independent = sample.iloc[::months]
    simple = np.polyfit(np.log(independent["cape"]), independent["future_return"], 1)
    quintiles = sample.assign(bucket=pd.qcut(sample["cape"], 5, labels=[f"Q{i}" for i in range(1, 6)]))
    buckets = [
        {"bucket": str(label), "cape_low": float(group["cape"].min()), "cape_high": float(group["cape"].max()),
         "months": int(len(group)), "median_return": float(group["future_return"].median())}
        for label, group in quintiles.groupby("bucket", observed=True)
    ]
    latest = data.dropna(subset=["cape"]).iloc[-1]
    return {
        "horizon_years": horizon_years,
        "observations": int(len(sample)),
        "independent_windows": int(len(independent)),
        "first_start": str(sample["date"].iloc[0]), "last_start": str(sample["date"].iloc[-1]),
        "fit": fit,
        "non_overlapping": {"slope": float(simple[0]), "windows": int(len(independent))},
        "buckets": buckets,
        "latest": {"month": str(latest["date"]), "cape": float(latest["cape"])},
        "points": [{"month": str(row.date), "cape": float(row.cape), "future_return": float(row.future_return),
                    "decade_start": bool(i % months == 0)} for i, row in enumerate(sample.itertuples(index=False))],
        "method": CAPE_METHOD,
        "conclusion": _conclusion(fit, len(sample), len(independent)),
    }


def _conclusion(fit: dict, observations: int, windows: int) -> str:
    if fit["slope_high"] < 0:
        finding = (f"In this sample, months with a higher CAPE were followed by lower 10-year real returns: each 10% "
                   f"higher CAPE goes with about {abs(fit['slope']) * np.log(1.1):.1%} a year lower return "
                   f"(95% interval for the slope {fit['slope_low']:.3f} to {fit['slope_high']:.3f} per unit of log CAPE).")
    elif fit["slope_low"] > 0:
        finding = "In this sample, higher CAPE months were followed by higher 10-year real returns."
    else:
        finding = "In this sample, the relationship between CAPE and later 10-year real returns is not distinguishable from zero once overlap is allowed for."
    return (f"{finding} The {observations:,} monthly observations contain only about {windows} non-overlapping decades, "
            "so the evidence is much thinner than the count suggests. This is an in-sample association over the whole "
            "period, not a tested forecast or a timing rule.")


def valuation_study() -> dict:
    frame, info = load()
    cape = cape_study(frame)
    if info["synthetic"]:
        cape["conclusion"] = ("Synthetic data, so this describes the generator, not the stock market. "
                              + cape["conclusion"])
    return {"data": info, "sources": DATA_SOURCES[info["kind"]]["sources"],
            "present_value": dividend_present_value(frame), "cape": cape}
