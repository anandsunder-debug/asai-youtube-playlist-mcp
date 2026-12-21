import unittest

from growth_intelligence import analyze_growth


class GrowthIntelligenceTests(unittest.TestCase):
    def test_four_signals_and_net_subscribers(self):
        report = {
            "source": "fixture",
            "daily_headers": ["day", "views", "estimatedMinutesWatched", "subscribersGained", "subscribersLost", "averageViewDuration"],
            "daily_rows": [
                ["2026-01-01", 100, 50, 3, 1, 30],
                ["2026-01-02", 100, 50, 2, 1, 30],
                ["2026-01-03", 50, 20, 1, 4, 20],
                ["2026-01-04", 50, 20, 1, 4, 20],
            ],
            "traffic_headers": ["trafficSourceType", "views"],
            "traffic_rows": [["SHORTS", 200], ["BROWSE", 100]],
        }
        result = analyze_growth(report)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["signals"]["conversion"]["net_subscribers"], -3)
        self.assertEqual(result["signals"]["discovery"]["views"], 300)
        self.assertEqual(result["signals"]["loyalty"]["status"], "unavailable")
        self.assertTrue(any(x["agent"] == "subscriber_health" for x in result["agents"]))
        self.assertTrue(any(x["agent"] == "discovery" for x in result["recommendations"]))

    def test_missing_metrics_are_not_zero(self):
        result = analyze_growth({"daily_headers": ["day"], "daily_rows": [["2026-01-01"]]})
        self.assertIsNone(result["signals"]["discovery"]["views"])
        self.assertIsNone(result["signals"]["conversion"]["subscribers_gained"])
        self.assertEqual(result["signals"]["loyalty"]["status"], "unavailable")

    def test_empty_report_is_explicit(self):
        result = analyze_growth({"daily_headers": [], "daily_rows": []})
        self.assertEqual(result["status"], "insufficient_data")
        self.assertEqual(result["recommendations"], [])


if __name__ == "__main__":
    unittest.main()
