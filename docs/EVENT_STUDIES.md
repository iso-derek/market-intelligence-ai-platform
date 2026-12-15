# Release-aware event studies

D6.1 adds a deterministic market-adjusted event-study diagnostic. A release before the 21:00 UTC fixture close maps to that trading session; an after-close or non-trading-day release maps to the next available session. Price records must also be available by the analysis cutoff.

For instrument return `r_i,t` and the equal-weight return of the other fixture instruments `r_m,t`:

`AR_i,t = r_i,t - r_m,t`

`CAR_i,[a,b] = sum(AR_i,t)` for relative days `a` through `b`.

The dashboard uses a three-session `[-1,+1]` window. The fixture is too short for a market-model estimation window, standard errors, multiple-event inference, or causal claims. Results are educational mechanics, not evidence that the release caused the return.

## Market Shock Lab

The historical lab covers the 17 federal funds target range changes announced from 2022 through 2025. Day 0 uses the announcement session in the [Fed meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), which can precede the effective date shown in the [target rate history](https://www.federalreserve.gov/fomc/fundsrate.htm). Holds are excluded.

### Data and reuse

Yahoo Finance does not grant redistribution rights for its prices, so the repository does not ship them.

- `data/fixtures/fomc_market_windows_synthetic.csv` is committed and used by default and in tests. Announcement dates, rate changes and NYSE trading sessions are real. The IVV and IEF paths are seeded random walks (`scripts/make_synthetic_fomc_fixture.py`, seed 252) with no built-in announcement effect. Both apps show a synthetic-data warning when it is in use.
- `python scripts/fetch_fomc_market_windows.py` rebuilds the windows from Yahoo Finance daily adjusted closes for [IVV](https://finance.yahoo.com/quote/IVV/history/) and [IEF](https://finance.yahoo.com/quote/IEF/history/) into `data/runtime/fomc_market_windows.csv`. That folder is git-ignored. When the file exists, both apps use it and label it with its retrieval date. Set `MARKET_SHOCK_DATA` to a CSV path to choose a file explicitly.

Each event contains five common ETF trading sessions on either side of the announcement, indexed to 100 on day −5. Both apps calculate the displayed return as the index at the selected session divided by its value on day −1, minus one. The comparison reports a separate median for hikes and cuts at the two selected endpoints.

IVV covers large-cap U.S. equities. IEF represents 7–10 year U.S. Treasury bonds. Daily returns can reflect changes in policy expectations, other news, and Fed guidance. The lab describes a bounded historical sample.
