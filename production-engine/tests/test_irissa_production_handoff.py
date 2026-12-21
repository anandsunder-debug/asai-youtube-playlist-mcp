import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from irissa_script import router_factory


class IrissaProductionHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp.name) / "irissa.sqlite3")
        app = FastAPI()

        def admin_auth(value):
            if value != "Bearer test-admin":
                raise HTTPException(401, "Unauthorized")

        app.include_router(router_factory(admin_auth, self.db_path))
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer test-admin"}
        response = self.client.post(
            "/api/irissa/scripts/generate",
            headers=self.headers,
            json={
                "title": "Mallanna automation test",
                "premise": "Boss asks Mallanna to automate the office.",
                "conflict": "The automation misses one important step.",
                "twist": "The boss discovers the missing approval.",
                "punchline": "Automation fast saar, approval maatram manual!",
                "target_seconds": 50,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.script_id = response.json()["id"]

    def tearDown(self):
        self.temp.cleanup()

    def test_handoff_requires_authentication(self):
        response = self.client.post(
            f"/api/irissa/scripts/{self.script_id}/send-to-production"
        )
        self.assertEqual(response.status_code, 401)

    def test_missing_script_returns_404(self):
        response = self.client.post(
            "/api/irissa/scripts/not-a-script/send-to-production",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 404)

    def test_handoff_creates_ordered_readable_scene_tasks(self):
        response = self.client.post(
            f"/api/irissa/scripts/{self.script_id}/send-to-production",
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["scene_count"], 4)
        self.assertEqual(payload["expected_duration_seconds"], 24)
        self.assertTrue(payload["approval_required"])

        connection = sqlite3.connect(self.db_path)
        rows = connection.execute(
            "SELECT scene,prompt,status FROM free_worker_tasks WHERE job_id=? ORDER BY scene",
            (payload["job_id"],),
        ).fetchall()
        connection.close()
        self.assertEqual([row[0] for row in rows], [1, 2, 3, 4])
        self.assertTrue(all(row[2] == "queued" for row in rows))
        for scene_number, prompt, _ in rows:
            self.assertLessEqual(len(prompt), 1200)
            self.assertIn(f"SCENE {scene_number}:", prompt)
            self.assertIn("DIALOGUE:", prompt)
            self.assertNotIn("no character animation", prompt.lower())

    def test_repeat_handoff_is_idempotent(self):
        url = f"/api/irissa/scripts/{self.script_id}/send-to-production"
        first = self.client.post(url, headers=self.headers)
        second = self.client.post(url, headers=self.headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["job_id"], second.json()["job_id"])
        self.assertTrue(second.json()["idempotent"])
        connection = sqlite3.connect(self.db_path)
        jobs = connection.execute("SELECT COUNT(*) FROM automated_production_jobs").fetchone()[0]
        tasks = connection.execute("SELECT COUNT(*) FROM free_worker_tasks").fetchone()[0]
        connection.close()
        self.assertEqual(jobs, 1)
        self.assertEqual(tasks, 4)


if __name__ == "__main__":
    unittest.main()
