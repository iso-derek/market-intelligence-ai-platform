"""Contract tests for the JSON API behind the Market Signal web app.

The evidence database and saved runs go to a temporary folder; nothing touches
data/runtime or runs/, and no network fetch is made.
"""
import os
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["MARKET_INTELLIGENCE_DB"] = str(Path(_TMP.name) / "evidence.db")
os.environ["MARKET_INTELLIGENCE_RUNS"] = str(Path(_TMP.name) / "runs")
SHOCK_FIXTURE = Path(__file__).resolve().parents[1] / "data" / "fixtures" / "fomc_market_windows_synthetic.csv"
os.environ["MARKET_SHOCK_DATA"] = str(SHOCK_FIXTURE)
os.environ["SHILLER_DATA"] = str(Path(__file__).resolve().parents[1] / "data" / "fixtures" / "shiller_monthly_synthetic.csv")

import pandas as pd  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402


class MarketSignalApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        _TMP.cleanup()

    def get(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_demo_news_counts_only_real_risk_flags(self):
        news = self.get("/api/news")
        self.assertTrue(news["synthetic"])
        flagged = sum(1 for item in self.get("/api/news?limit=500")["headlines"] if item["risk"])
        self.assertEqual(news["kpis"]["risk_flagged"], flagged)
        self.assertTrue(all("none" not in [flag.lower() for flag in item["risk"]] for item in news["headlines"]))

    def test_demo_headlines_are_never_cited_but_uploads_are(self):
        self.assertTrue(self.client.post("/api/news/brief", json={"query": "interest rates"}).json()["abstained"])
        csv = ("headline,published_at,url,source\n"
               "Alpha Industries raises guidance on interest rates,2026-01-10T10:00:00Z,https://example.com/a,Example Wire\n")
        upload = self.client.post("/api/news/upload", json={"csv": csv})
        self.assertEqual(upload.status_code, 200, upload.text)
        brief = self.client.post("/api/news/brief", json={"source": upload.json()["source"], "query": "interest rates"}).json()
        self.assertFalse(brief["abstained"])
        self.assertEqual(brief["claims"][0]["url"], "https://example.com/a")

    def test_markets_respect_the_historical_view(self):
        before = self.get("/api/markets?view=before-revisions")
        after = self.get("/api/markets?view=revised")
        cpi = lambda data: next(item["value"] for item in data["macro"]["latest"] if item["id"] == "CPI_YOY")  # noqa: E731
        self.assertEqual((cpi(before), cpi(after)), (2.9, 3.0))
        self.assertEqual(self.client.get("/api/markets?view=tomorrow").status_code, 400)
        self.assertEqual(self.get("/api/markets/event")["peers"], 2)

    @staticmethod
    def shock_returns(announcement, session):
        """Recompute one event's return from the CSV the API is reading."""
        data = pd.read_csv(SHOCK_FIXTURE, dtype={"announcement_date": str})
        event = data[data.announcement_date == announcement].set_index("session")
        return {asset: event.at[session, f"{asset}_index"] / event.at[-1, f"{asset}_index"] - 1 for asset in ("ivv", "ief")}

    def test_market_shock_anchors_returns_to_the_prior_trading_close(self):
        lab = self.get("/api/markets/shock")
        self.assertEqual((lab["event"]["date"], lab["event"]["change_bps"]), ("2024-09-18", -50))
        self.assertTrue(lab["event"]["url"].endswith("monetary20240918a.htm"))
        self.assertEqual((lab["data"]["kind"], lab["data"]["synthetic"]), ("synthetic", True))
        self.assertIn("Synthetic", lab["data"]["notice"])
        self.assertEqual([source["label"] for source in lab["sources"]], ["Fed meeting calendar and statements"])
        points = {point["session"]: point for point in lab["points"]}
        self.assertEqual(list(points), list(range(-5, 6)))
        self.assertEqual((points[-1]["ivv"], points[-1]["ief"]), (0, 0))
        for session in (0, 5):
            expected = self.shock_returns("2024-09-18", session)
            self.assertAlmostEqual(points[session]["ivv"], expected["ivv"], places=12)
            self.assertAlmostEqual(points[session]["ief"], expected["ief"], places=12)
        self.assertEqual([(group["label"], group["count"]) for group in lab["comparison"]],
                         [("Rate hikes", 11), ("Rate cuts", 6)])

    def test_market_shock_window_counts_trading_sessions_and_updates_medians(self):
        lab = self.get("/api/markets/shock?announcement=2022-06-15&window=3")
        self.assertEqual(lab["event"]["change_bps"], 75)
        self.assertEqual(len(lab["points"]), 7)
        self.assertEqual(lab["points"][-1]["date"], "2022-06-21")
        events = {event["date"]: event["change_bps"] for event in lab["events"]}
        hikes = [self.shock_returns(day, 3)["ivv"] for day, bps in events.items() if bps > 0]
        cuts = [self.shock_returns(day, 3)["ief"] for day, bps in events.items() if bps < 0]
        self.assertAlmostEqual(lab["comparison"][0]["through_window"]["ivv"], float(pd.Series(hikes).median()), places=12)
        self.assertAlmostEqual(lab["comparison"][1]["through_window"]["ief"], float(pd.Series(cuts).median()), places=12)
        self.assertEqual(self.client.get("/api/markets/shock?announcement=2022-06-16").status_code, 422)
        self.assertEqual(self.client.get("/api/markets/shock?window=0").status_code, 422)
        self.assertEqual(self.client.get("/api/markets/shock?window=6").status_code, 422)

    def test_valuation_study_separates_the_two_analyses_and_labels_synthetic_data(self):
        study = self.get("/api/valuation")
        self.assertTrue(study["data"]["synthetic"])
        self.assertEqual(set(study), {"data", "sources", "present_value", "cape"})
        pv, cape = study["present_value"], study["cape"]
        self.assertEqual(len(pv["series"]), pv["years"])
        self.assertIn("Hindsight illustration", pv["assumptions"])
        self.assertEqual(len(cape["points"]), cape["observations"])
        self.assertGreater(cape["observations"], 10 * cape["independent_windows"])
        self.assertIn("non-overlapping decades", cape["conclusion"])

    def test_watchlist_neutral_stress_changes_nothing(self):
        data = self.get("/api/watchlist?tickers=ALP,BET")
        self.assertEqual([row["ticker"] for row in data["snapshot"]], ["ALP", "BET"])
        neutral = self.get("/api/watchlist/stress?tickers=ALP&revenue=0&margin_bps=0&assets=0&liabilities=0&debt=0&equity=0")
        self.assertAlmostEqual(neutral["rows"][0]["change"], 0.0, places=9)

    def test_filings_answer_with_citation_or_abstain(self):
        answer = self.get("/api/filings/answer?q=What amounts did Alpha's warranty correction change net income from and to?")
        self.assertEqual(answer["status"], "answered")
        self.assertEqual(answer["citations"][0]["page"], 3)
        early = self.get("/api/filings?view=beta-only")
        self.assertEqual([doc["company"] for doc in early["documents"]], ["Beta Retail"])

    def test_workflow_runs_save_once_and_compare(self):
        workflow = self.get("/api/workflow?company=ALP")
        self.assertEqual([step["role"] for step in workflow["trace"]][:3], ["Company", "Macro", "News"])
        self.assertTrue(all("_" not in claim["label"] for claim in workflow["report"]["claims"]))
        first = self.client.post("/api/workflow/runs", json={"company": "ALP"}).json()
        repeat = self.client.post("/api/workflow/runs", json={"company": "ALP"}).json()
        self.assertTrue(first["created"])
        self.assertFalse(repeat["created"])
        self.client.post("/api/workflow/runs", json={"company": "ALP", "view": "before-revisions"})
        runs = self.get("/api/workflow/runs")["runs"]
        self.assertEqual(len(runs), 2)
        comparison = self.get(f"/api/workflow/compare?base={runs[1]['id']}&target={runs[0]['id']}")
        self.assertTrue(comparison["rows"])

    def test_graph_and_operations(self):
        self.assertLess(len(self.get("/api/graph?view=feb")["edges"]), len(self.get("/api/graph?view=mar")["edges"]))
        self.assertIn("health", self.get("/api/operations"))


if __name__ == "__main__":
    unittest.main()
