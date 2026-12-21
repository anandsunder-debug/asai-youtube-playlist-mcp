import unittest
from fastapi import HTTPException
from irissa_script import compose

class ScriptComposerTests(unittest.TestCase):
    def brief(self, **extra):
        data = {
            "title": "Mallanna Automate Chesindu!",
            "premise": "Boss asks Mallanna to automate daily video production.",
            "conflict": "Mallanna says scripts are automatic but rendering is still pending.",
            "twist": "The boss asks whether salary increments are automated too.",
            "punchline": "System automatic saar... increment maatram manual approval!",
            "language": "Telangana Telugu",
            "target_seconds": 50,
        }
        data.update(extra)
        return data

    def test_returns_four_timed_scenes_and_script_ready_content(self):
        result = compose(self.brief())
        self.assertEqual(len(result["scenes"]), 4)
        self.assertEqual(result["scenes"][0]["start_seconds"], 0)
        self.assertEqual(result["scenes"][-1]["end_seconds"], 50)
        self.assertIn("Mallanna", result["script_text"])
        self.assertEqual(result["generator"], "irissa_template_composer_v1")
        self.assertIn("no video or audio", result["production_notes"][-1])

    def test_rejects_missing_premise(self):
        with self.assertRaises(HTTPException):
            compose(self.brief(premise=""))

    def test_rejects_duration_outside_bounds(self):
        with self.assertRaises(HTTPException):
            compose(self.brief(target_seconds=120))

    def test_rejects_non_integer_duration(self):
        with self.assertRaises(HTTPException):
            compose(self.brief(target_seconds="50"))

    def test_custom_character_names_are_used(self):
        result = compose(self.brief(lead_character="Mallanna", foil_character="Manager"))
        self.assertEqual(result["scenes"][0]["dialogue"][0]["character"], "Manager")
        self.assertEqual(result["scenes"][0]["dialogue"][1]["character"], "Mallanna")

if __name__ == "__main__":
    unittest.main()
