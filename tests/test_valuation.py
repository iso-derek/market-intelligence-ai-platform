"""Valuation study: present-value recursion, CAPE windows, HAC errors and data labelling."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import valuation  # noqa: E402
from valuation import (SYNTHETIC_PATH, cape_study, dividend_present_value, load, newey_west_ols,  # noqa: E402
                       shiller_month, valuation_study)


def flat_market(years: int = 40, price: float = 100.0, dividend: float = 4.0) -> Path:
    months = pd.period_range("1950-01", periods=years * 12, freq="M")
    frame = pd.DataFrame({"date": months.astype(str), "price": price, "dividend": dividend, "earnings": 8.0,
                          "cpi": 50.0, "source": "synthetic", "retrieved": "test"})
    folder = Path(tempfile.mkdtemp())
    path = folder / "flat.csv"
    frame.to_csv(path, index=False)
    return path


class PresentValueTests(unittest.TestCase):
    def test_constant_dividend_at_its_yield_reproduces_a_flat_price(self):
        frame, _ = load(flat_market())
        result = dividend_present_value(frame, discount_rate=0.04)
        values = [point["present_value"] for point in result["series"]]
        np.testing.assert_allclose(values, 100.0)
        self.assertEqual(result["years"], 40)

    def test_default_discount_rate_is_the_realised_real_return(self):
        frame, _ = load(flat_market())
        # Flat price plus 4/12 a month: 12 monthly gross returns of 1 + 1/300.
        expected = (1 + 1 / 300) ** 12 - 1
        self.assertAlmostEqual(dividend_present_value(frame)["discount_rate"], expected, places=10)

    def test_present_value_is_smoother_than_price_in_the_fixture(self):
        result = valuation_study()["present_value"]
        self.assertLess(result["volatility"]["present_value"], result["volatility"]["price"])


class CapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame, _ = load(SYNTHETIC_PATH)
        cls.study = cape_study(cls.frame)

    def test_cape_uses_trailing_ten_year_real_earnings(self):
        point = self.study["points"][0]
        position = int(self.frame.index[self.frame["date"].astype(str) == point["month"]][0])
        window = self.frame["real_earnings"].iloc[position - 119: position + 1]
        self.assertEqual(len(window), 120)
        self.assertAlmostEqual(point["cape"], self.frame["real_price"].iloc[position] / window.mean(), places=10)

    def test_overlap_is_counted_and_labelled(self):
        study = self.study
        self.assertEqual(study["independent_windows"], -(-study["observations"] // 120))
        self.assertEqual(sum(point["decade_start"] for point in study["points"]), study["independent_windows"])
        self.assertIn("overlap", study["method"])
        self.assertIn("non-overlapping decades", study["conclusion"])
        self.assertLess(study["fit"]["slope_low"], study["fit"]["slope"])
        self.assertGreater(study["fit"]["slope_high"], study["fit"]["slope"])
        self.assertEqual(sum(bucket["months"] for bucket in study["buckets"]), study["observations"])

    def test_newey_west_matches_ols_slope_and_widens_with_overlap(self):
        rng = np.random.default_rng(3)
        x = np.cumsum(rng.normal(size=600))
        y = 0.5 * x + np.convolve(rng.normal(size=659), np.ones(60) / 60, mode="valid")
        plain, hac = newey_west_ols(x, y, lags=0), newey_west_ols(x, y, lags=59)
        self.assertAlmostEqual(hac["slope"], np.polyfit(x, y, 1)[0], places=10)
        self.assertGreater(hac["slope_se"], plain["slope_se"])


class DataTests(unittest.TestCase):
    def test_shiller_decimal_months(self):
        self.assertEqual(shiller_month(1871.1), "1871-10")
        self.assertEqual(shiller_month(1871.01), "1871-01")
        self.assertEqual(shiller_month(2024.12), "2024-12")
        with self.assertRaises(ValueError):
            shiller_month(1871.13)

    def test_committed_fixture_is_synthetic_and_the_result_says_so(self):
        with patch.dict(os.environ, {"SHILLER_DATA": str(SYNTHETIC_PATH)}):
            result = valuation_study()
        self.assertTrue(result["data"]["synthetic"])
        self.assertIn("Synthetic", result["data"]["notice"])
        self.assertTrue(result["cape"]["conclusion"].startswith("Synthetic data"))
        self.assertEqual(result["sources"], [])

    def test_local_copy_is_labelled_with_shiller_source(self):
        local = Path(tempfile.mkdtemp()) / "local.csv"
        pd.read_csv(SYNTHETIC_PATH).assign(source="shiller_ie_data", retrieved="2026-12-15").to_csv(local, index=False)
        with patch.dict(os.environ, {"SHILLER_DATA": str(local)}):
            result = valuation_study()
        self.assertFalse(result["data"]["synthetic"])
        self.assertEqual(result["data"]["retrieved"], "2026-12-15")
        self.assertEqual(result["sources"][0]["url"], "https://shillerdata.com/")
        self.assertTrue(result["cape"]["conclusion"].startswith("In this sample"))

    def test_gaps_and_mixed_sources_are_rejected(self):
        frame = pd.read_csv(SYNTHETIC_PATH)
        folder = Path(tempfile.mkdtemp())
        frame.drop(index=5).to_csv(folder / "gap.csv", index=False)
        frame.assign(source=["shiller_ie_data"] + ["synthetic"] * (len(frame) - 1)).to_csv(folder / "mixed.csv", index=False)
        with self.assertRaisesRegex(ValueError, "consecutive"):
            load(folder / "gap.csv")
        with self.assertRaisesRegex(ValueError, "one known source"):
            load(folder / "mixed.csv")

    def test_falls_back_to_fixture_without_local_copy(self):
        with patch.dict(os.environ, {}), patch.object(valuation, "LOCAL_PATH", Path("missing.csv")):
            os.environ.pop("SHILLER_DATA", None)
            self.assertEqual(valuation.data_path(), SYNTHETIC_PATH)


if __name__ == "__main__":
    unittest.main()
