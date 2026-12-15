# Valuation study

Two separate analyses inspired by Robert Shiller's work, shown on the React **Valuation study** page and in the Streamlit **Valuation study** workspace. Both use `src/valuation.py`.

## Data and reuse

Shiller's monthly data (`ie_data.xls`, https://shillerdata.com/) states no license or redistribution terms. Its disclaimer only places the risk of use on the user. The repository therefore does not ship it.

- **Committed:** `data/fixtures/shiller_monthly_synthetic.csv` is used by default and in tests. It has the same layout and is produced by `scripts/make_synthetic_shiller_fixture.py` (seed 1981).
  - Earnings, the price/earnings multiple and CPI are random walks, and dividends are a fixed share of earnings.
  - The multiple has no pull back to an average.
  - The one built-in link between valuation and later returns is the dividend yield.
  - Both apps show a synthetic-data warning.
- **Local only:** `pip install xlrd` then `python scripts/fetch_shiller_data.py` writes the real series to `data/runtime/shiller_monthly.csv`. That folder is git-ignored.
  - When the file exists, both apps use it and label it with its retrieval date.
  - `--xls path` parses a file you downloaded yourself.
  - `SHILLER_DATA` picks a CSV explicitly.

All values are deflated by CPI to the last month in the file.

## 1 · Dividend present value (illustration)

For each January, the ex-post rational price `P*` discounts the real dividends actually paid afterwards at one constant real rate: `P*_t = (P*_{t+1} + D_t) / (1 + r)`. The page compares the volatility of annual log changes in `P` and `P*`.

**Assumptions:**
- Hindsight.
- A constant discount rate: the sample's realised real total return.
- Year-end dividends.
- The last actual price as the terminal value. This dominates the final years.

Following Shiller (1981, "Do Stock Prices Move Too Much to be Justified by Subsequent Changes in Dividends?"), a price that is a rational forecast of `P*` should be *less* volatile than `P*`. This is an illustration of that argument, not a formal variance-bounds test.

## 2 · CAPE and the next 10 years

- **CAPE:** the real price divided by the average real earnings of the previous 120 months.
- **Outcome:** the annualised real total return over the next 120 months. Monthly dividends are one-twelfth of the annual rate and are reinvested.
- **Overlap:** each month starts a new window, so consecutive observations share up to 119 months of returns. The page shows the number of monthly observations next to the number of non-overlapping decades.
- **Uncertainty:**
  - OLS of the return on `log(CAPE)` with Newey–West (Bartlett, 119 lags) standard errors.
  - A non-overlapping slope (one window per decade).
  - Medians by CAPE quintile.
- **What it supports:** the conclusion is written from the fitted interval. It states that the result is an in-sample association with few independent decades, not a forecast.
  - Valuation ratios are persistent, so small-sample regressions are biased (Stambaugh 1999), and HAC intervals can still be too narrow.
  - An out-of-sample test is a natural next step.
