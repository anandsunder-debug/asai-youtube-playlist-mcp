import unittest
from gemini_script_video import compile_script, digest

class ScriptCompilerTests(unittest.TestCase):
    def test_paragraphs_become_ordered_vertical_scenes(self):
        scenes = compile_script("Manager: AI attendance is live.\nMallanna: Present sir!", target_seconds=12)
        self.assertEqual([s["scene"] for s in scenes], [1, 2])
        self.assertEqual(sum(s["duration_seconds"] for s in scenes), 12)
        self.assertTrue(all("9:16" in s["prompt"] for s in scenes))

    def test_rejects_empty_and_too_many_scenes(self):
        with self.assertRaises(ValueError):
            compile_script(" ")
        with self.assertRaises(ValueError):
            compile_script("\n".join("line " + str(i) for i in range(13)))

    def test_hash_is_stable(self):
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))

if __name__ == "__main__":
    unittest.main()
