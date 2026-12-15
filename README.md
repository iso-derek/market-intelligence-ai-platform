# Market Signal

**What actually moves markets, and what did investors know at the time?**

Market Signal is a macro-markets research lab. It studies how stocks and bonds respond to central-bank decisions, and whether valuation levels have told investors anything about long-run returns. Every data point carries the time it became available, so a study can only use what was knowable on its date.

> Educational and research project. It does not provide investment advice or trading signals. No hosted deployment is claimed. Deployment requires separate approval.

## Research studies (real data)

| Study | Question | Data | Where |
|---|---|---|---|
| **Market Shock Lab** | How did stocks (IVV) and Treasuries (IEF) move in the trading sessions around each of the 17 Fed rate changes in 2022–2025? How do hikes compare with cuts? | Fed statement dates; adjusted closes fetched locally | `src/market_shock.py`, [event studies](docs/EVENT_STUDIES.md) |
| **Valuation study** | (1) Did prices move more than the dividends behind them justified? (2) Did a high CAPE come before lower 10-year real returns? | Robert Shiller's monthly U.S. stock market data, 1871 onward, fetched locally | `src/valuation.py`, [valuation study](docs/VALUATION_STUDY.md) |
| **Company accounts** | Annual revenue, income, balance-sheet items and ratios, as they were known on any chosen date | SEC EDGAR XBRL API (US government data) | `src/sec_edgar.py`, Company accounts page |
| **Official central-bank news** | Dated Federal Reserve and ECB announcements, keeping publication time and retrieval time separate | Fed and ECB public feeds | News page → Official feeds |

**Data rights.** Neither Yahoo Finance nor Shiller's data page grants redistribution rights. Their data is fetched to git-ignored `data/runtime/` on your machine and never committed:

```bash
python scripts/fetch_fomc_market_windows.py
pip install xlrd && python scripts/fetch_shiller_data.py
```

Without those files, the app uses clearly labelled **synthetic** stand-ins that match the shape of the real data. Every page that uses them shows a warning, and the tests run against them. The SEC asks automated tools to identify themselves, so set `SEC_USER_AGENT` (for example `"Your Name you@example.com"`) before using Company accounts. Responses are cached for 7 days in `data/cache/sec/`.

## Findings so far (real data, run locally)

- **Excess volatility (1871–2025):** real prices moved 17.4% a year, against 1.9% for the present value of the dividends that were actually paid afterwards, discounted at the sample's 7.04% real return. This is Shiller's (1981) pattern, reproduced.
- **CAPE and the next decade:** across 1,630 monthly windows, a 10% higher CAPE went with about 0.6% a year lower real return. The slope is −0.066 per unit of log CAPE (overlap-adjusted 95% interval −0.092 to −0.039), and −0.072 using only the 14 non-overlapping decades. Median 10-year real returns fall from +10.6% a year in the cheapest fifth of months to +4.5% in the most expensive. **Caveats:** this is in-sample, there are only 14 independent decades, and the slope estimate is known to be biased in small samples. It is not a timing rule. CAPE was 40.0 in September 2026.
- **The Fed's 50 bp cut, 18 September 2024:** five trading days later, IVV was +1.53% and IEF −0.90%, both measured from the close before the announcement.

## Research infrastructure (shown on teaching samples)

These pages demonstrate how research tools behave, using small invented samples. Their results describe the samples, not the market:

- **Watchlist and stress scenarios:** point-in-time prices, fundamentals and deterministic shocks (`src/watchlist.py`, `src/scenario_analysis.py`)
- **Markets & macro:** revision-aware macro vintages, a rates and FX snapshot, and event windows tied to release times (`src/market_data.py`, `src/rates_fx.py`, `src/event_study.py`)
- **Filings:** passage retrieval with TF-IDF and LSA, and extractive answers that cite their passages and abstain when the evidence is thin. The corpus is three fictional annual reports.
- **News sentiment:** a transparent keyword baseline. Optional FinBERT was evaluated on 18 and 30 author-written headlines, far too few to show that one method is better (see [sentiment evaluation](docs/SENTIMENT_EVALUATION.md)).
- **Research desk and evidence graph:** typed research workflows, saved and comparable runs, and a source-linked evidence graph
- **Persistence:** a SQLite source registry with append-only snapshots and replay (`src/persistence.py`)

## Run it

Requires Python 3.12+ (and Node.js 20+ for the web app).

**Web app (main interface):** React and TypeScript on a FastAPI backend.

```bash
pip install -r requirements.txt
cd web && npm install && npm run build && cd ..
python -m uvicorn api.main:app --port 8000
```

Then open http://localhost:8000. For live reloading, run `python -m uvicorn api.main:app --reload --port 8000` and `cd web && npm run dev`, then open http://localhost:5173. You can point the app at specific data files with `MARKET_SHOCK_DATA` and `SHILLER_DATA`.

**Streamlit research view:** on Windows, double-click `Start.cmd` or run `py -3.13 launch.py`. Elsewhere, run `python3.12 launch.py`. See the [quick start](docs/QUICKSTART.md).

**Tests and research runs:**

```bash
python launch.py tests
python launch.py research          # recorded run under runs/
python launch.py research --live   # includes the live Fed and ECB feeds
```

## Architecture

```text
src/      shared, tested analysis code: studies, point-in-time data access, retrieval, persistence
api/      FastAPI endpoints that call src/ and serve the built React app
web/      React + TypeScript front end (the product interface)
app.py    Streamlit research view on the same src/ code
scripts/  local data fetchers and synthetic-fixture generators
tests/    unit, API and Streamlit tests (run in CI on Linux and Windows, Python 3.12 and 3.13)
docs/     methods, assumptions, evaluations and recorded results
```

**Interface policy:** React is the product interface and gets every feature in full. Streamlit is a lean research view: it keeps its existing pages and shows new results as simple tables and charts.

## Methods and limits

- [Event studies](docs/EVENT_STUDIES.md) and [valuation study](docs/VALUATION_STUDY.md)
- [Market data methodology](docs/MARKET_DATA_METHODOLOGY.md), [rates and FX](docs/RATES_AND_FX.md), [scenario stress testing](docs/SCENARIO_STRESS_TESTING.md)
- [Sentiment evaluation](docs/SENTIMENT_EVALUATION.md), [retrieval evaluation](docs/RETRIEVAL_EVALUATION.md), [grounded filings Q&A](docs/GROUNDED_FILINGS_QA.md)
- [Data and model sources](docs/DATA_AND_MODEL_SOURCES.md), [persistence](docs/PERSISTENCE.md), [development status](docs/DEVELOPMENT_STATUS.md)

**General limits:**
- A headline reports a claim; it does not verify it.
- Sentiment describes language, not future returns.
- TF-IDF retrieval can miss synonyms.
- SQLite is a single-user local store.
- Uploaded data may be confidential, so do not expose it through a public instance.
- This project is independent and not endorsed by any data provider, central bank or model publisher.

## Roadmap

The next stage replaces the teaching samples with real data and sharpens the two studies:
- Measure Fed **surprises** (market-implied, from 2-year yields) rather than announced changes.
- Test CAPE **out of sample** against the historical average.
- Add Treasury and TIPS inflation expectations around CPI releases.

The cross-project roadmap and the record of which concepts have been learned and applied live in the [Fintech Research Lab hub](https://github.com/iso-derek/fintech-research-lab).

## Author

Derek Ohimai Isokpehi · [GitHub](https://github.com/iso-derek)
