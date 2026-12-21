import sqlite3
import unittest

from channel_organism import ensure_schema, run_cycle, record_feedback, organism_status


class ChannelOrganismTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        ensure_schema(self.db)

    def report(self):
        return {
            "source": "unit-test",
            "period": {"start": "2026-01-01", "end": "2026-01-06"},
            "daily_headers": ["day", "views", "subscribersGained", "subscribersLost",
                              "averageViewPercentage", "averageViewDuration"],
            "daily_rows": [
                ["2026-01-01", 1000, 10, 1, 50, 40],
                ["2026-01-02", 1000, 8, 1, 48, 38],
                ["2026-01-03", 1000, 7, 1, 45, 36],
                ["2026-01-04", 500, 2, 3, 30, 22],
                ["2026-01-05", 500, 2, 3, 28, 20],
                ["2026-01-06", 500, 1, 3, 25, 18],
            ],
        }

    def test_cycle_detects_decline_and_retention(self):
        result = run_cycle(self.db, self.report())
        self.assertEqual(result["status"], "ok")
        self.assertTrue(any(x["agent"] == "discovery" for x in result["diagnoses"]))
        self.assertTrue(any(x["agent"] == "retention" for x in result["diagnoses"]))
        self.assertFalse(result["safety"]["youtube_writes"])
        self.assertEqual(organism_status(self.db)["cycles_completed"], 1)

    def test_missing_metrics_remain_unknown(self):
        report = {"daily_headers": ["day", "views"],
                  "daily_rows": [["d1", 1], ["d2", 2], ["d3", 3], ["d4", 4]]}
        result = run_cycle(self.db, report)
        self.assertIsNone(result["signals"]["loyalty"]["returning_viewers"])
        self.assertIsNone(result["signals"]["retention"]["average_view_percentage"])

    def test_feedback_learning_is_bounded_and_sample_gated(self):
        for _ in range(4):
            record_feedback(self.db, None, "discovery", "helpful")
        self.assertEqual(organism_status(self.db)["weights"]["discovery"], 1.0)
        record_feedback(self.db, None, "discovery", "helpful")
        weight = organism_status(self.db)["weights"]["discovery"]
        self.assertGreaterEqual(weight, 0.90)
        self.assertLessEqual(weight, 1.10)
        self.assertGreater(weight, 1.0)

    def test_feedback_rejects_unknown_agent(self):
        with self.assertRaises(ValueError):
            record_feedback(self.db, None, "publisher", "helpful")


if __name__ == "__main__":
    unittest.main()
