import unittest
from evolution_engine import build_universe, four_signal_fitness, discover_opportunities, evaluate

class EvolutionEngineTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"content_id":"a","tags":["comedy","technology"],"views":1000,"engaged_views":500,"avg_viewed_pct":120,"subscribers":5},
            {"content_id":"b","tags":["comedy","technology"],"views":800,"engaged_views":400,"avg_viewed_pct":110,"subscribers":4},
            {"content_id":"c","tags":["comedy","food"],"views":600,"engaged_views":300,"avg_viewed_pct":105,"subscribers":3}]
    def test_graph(self):
        g = build_universe(self.rows)
        self.assertEqual(g["content_count"], 3)
        self.assertTrue(any(e["source"] == "comedy" and e["target"] == "technology" for e in g["edges"]))
    def test_signals(self):
        self.assertEqual(set(four_signal_fitness(self.rows)["signals"]),
                         {"vitality","resonance","growth","adaptation"})
    def test_supported_hypothesis(self):
        self.assertIn("comedy", [x["theme"] for x in discover_opportunities(self.rows)])
        self.assertNotIn("food", [x["theme"] for x in discover_opportunities(self.rows)])
    def test_shadow_governance(self):
        p = evaluate(self.rows)["execution_policy"]
        self.assertEqual(p["mode"], "shadow")
        self.assertFalse(p["may_publish_or_modify_channel"])
    def test_empty(self):
        self.assertEqual(build_universe([])["content_count"], 0)
        self.assertEqual(four_signal_fitness([])["status"], "insufficient_data")

if __name__ == "__main__":
    unittest.main()
