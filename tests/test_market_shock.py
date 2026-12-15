"""Market Shock Lab: window construction and data-source labelling."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import market_shock  # noqa: E402
from market_shock import FED_RATE_CHANGES, MAX_WINDOW, SYNTHETIC_PATH, build_windows, market_shock as shock  # noqa: E402


def prices_around(day: str, sessions: int = 30) -> pd.DataFrame:
    index = pd.bdate_range(end=pd.Timestamp(day) + pd.offsets.BDay(sessions // 2), periods=sessions)
    return pd.DataFrame({"ivv": np.linspace(100, 129, sessions), "ief": np.linspace(50, 64.5, sessions)}, index=index)


class BuildWindowsTests(unittest.TestCase):
    def test_window_is_indexed_to_first_session_and_centred_on_announcement(self):
        windows = build_windows(prices_around("2024-09-18"), "synthetic", "generated", {"2024-09-18": -50})
        self.assertEqual(windows.session.tolist(), list(range(-MAX_WINDOW, MAX_WINDOW + 1)))
        self.assertEqual(windows.set_index("session").at[0, "trading_date"], "2024-09-18")
        self.assertEqual(windows.iloc[0][["ivv_index", "ief_index"]].tolist(), [100.0, 100.0])
        self.assertTrue((windows.change_bps == -50).all())

    def test_rejects_non_trading_announcement_and_short_history(self):
        with self.assertRaisesRegex(ValueError, "not a trading session"):
            build_windows(prices_around("2024-09-18"), "synthetic", "generated", {"2024-09-21": 25})
        with self.assertRaisesRegex(ValueError, "Not enough sessions"):
            build_windows(prices_around("2024-09-18").iloc[12:], "synthetic", "generated", {"2024-09-18": -50})
        with self.assertRaisesRegex(ValueError, "Unknown data source"):
            build_windows(prices_around("2024-09-18"), "vendor", "today", {"2024-09-18": -50})


class DataSourceTests(unittest.TestCase):
    def test_committed_fixture_is_synthetic_and_covers_every_rate_change(self):
        data = pd.read_csv(SYNTHETIC_PATH, dtype={"announcement_date": str})
        self.assertEqual(set(data.source), {"synthetic"})
        self.assertEqual(dict(data[data.session == 0][["announcement_date", "change_bps"]].values), FED_RATE_CHANGES)

    def test_result_reports_the_source_of_the_file_it_read(self):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder) / "local.csv"
            data = pd.read_csv(SYNTHETIC_PATH)
            data.assign(source="yahoo_adjusted_close", retrieved="2026-12-15").to_csv(local, index=False)
            with patch.dict(os.environ, {"MARKET_SHOCK_DATA": str(local)}):
                result = shock()
            self.assertEqual((result["data"]["kind"], result["data"]["synthetic"]), ("yahoo_adjusted_close", False))
            self.assertEqual(result["data"]["retrieved"], "2026-12-15")
            self.assertEqual(len(result["sources"]), 3)
        with patch.dict(os.environ, {"MARKET_SHOCK_DATA": str(SYNTHETIC_PATH)}):
            self.assertTrue(shock()["data"]["synthetic"])

    def test_falls_back_to_synthetic_fixture_without_local_market_data(self):
        with patch.dict(os.environ, {}, clear=False), patch.object(market_shock, "LOCAL_PATH", Path("missing.csv")):
            os.environ.pop("MARKET_SHOCK_DATA", None)
            self.assertEqual(market_shock.data_path(), SYNTHETIC_PATH)

    def test_mixed_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            mixed = Path(folder) / "mixed.csv"
            data = pd.read_csv(SYNTHETIC_PATH)
            data.loc[0, "source"] = "yahoo_adjusted_close"
            data.to_csv(mixed, index=False)
            with patch.dict(os.environ, {"MARKET_SHOCK_DATA": str(mixed)}), self.assertRaisesRegex(ValueError, "one known source"):
                shock()


if __name__ == "__main__":
    unittest.main()
