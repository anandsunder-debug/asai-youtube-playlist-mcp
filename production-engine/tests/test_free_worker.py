import os
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from free_worker import router_factory


class FreeWorkerWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "test.sqlite3"
        self.media = self.root / "media"
        self.old_token = os.environ.get("FREE_WORKER_TOKEN")
        os.environ["FREE_WORKER_TOKEN"] = "worker-test-secret"

        def admin_auth(value):
            if value != "Bearer admin-test-secret":
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="Unauthorized")

        app = FastAPI()
        app.include_router(router_factory(admin_auth, self.db, self.media))
        self.client = TestClient(app)
        self.admin = {"Authorization": "Bearer admin-test-secret"}
        self.worker = {"Authorization": "Bearer worker-test-secret"}

    def tearDown(self):
        self.client.close()
        if self.old_token is None:
            os.environ.pop("FREE_WORKER_TOKEN", None)
        else:
            os.environ["FREE_WORKER_TOKEN"] = self.old_token
        self.tmp.cleanup()

    def test_capability_is_free_only(self):
        response = self.client.get("/api/free-worker/capability")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["paid_generation_enabled"])
        self.assertTrue(response.json()["worker_configured"])

    def test_create_claim_status_and_reject_invalid_mp4(self):
        job_id = "irissa-self-test"
        created = self.client.post(
            "/api/free-worker/tasks",
            headers=self.admin,
            json={"job_id": job_id, "scenes": [
                {"scene": 1, "prompt": "Synthetic queue test scene; do not render"}
            ]},
        )
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(created.json()["pending"], 1)
        task_id = created.json()["tasks"][0]

        denied = self.client.post(
            "/api/free-worker/claim",
            json={"worker_id": "test-worker"},
        )
        self.assertEqual(denied.status_code, 401)

        claimed = self.client.post(
            "/api/free-worker/claim",
            headers=self.worker,
            json={"worker_id": "test-worker"},
        )
        self.assertEqual(claimed.status_code, 200, claimed.text)
        self.assertEqual(claimed.json()["task"]["id"], task_id)
        self.assertEqual(claimed.json()["task"]["status"], "running")

        before = self.client.get(
            f"/api/free-worker/jobs/{job_id}", headers=self.admin
        )
        self.assertEqual(before.status_code, 200)
        self.assertEqual(before.json()["scenes"][0]["status"], "running")
        self.assertFalse(before.json()["complete"])

        rejected = self.client.post(
            f"/api/free-worker/tasks/{task_id}/complete",
            headers=self.worker,
            files={"file": ("fake.mp4", b"not-an-mp4", "video/mp4")},
        )
        self.assertEqual(rejected.status_code, 400, rejected.text)

        after = self.client.get(
            f"/api/free-worker/jobs/{job_id}", headers=self.admin
        )
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after.json()["scenes"][0]["status"], "running")
        self.assertFalse(after.json()["complete"])

    def test_script_queues_free_cpu_scene_cards(self):
        response = self.client.post(
            "/api/free-worker/render-script",
            headers=self.admin,
            json={"job_id": "script-test", "scenes": ["మల్లన్నా! ఫైనల్ చూశావా?", "రిమోట్ ఎవరి చేతిలో ఉందో వాళ్లకే!"]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["pending"], 2)
        self.assertFalse(body["paid_generation"])
        self.assertEqual(body["renderer"], "self_hosted_cpu_text_cards")
        status = self.client.get("/api/free-worker/jobs/script-test", headers=self.admin)
        self.assertEqual(len(status.json()["scenes"]), 2)

    def test_admin_auth_is_required_for_enqueue_and_status(self):
        payload = {"job_id": "auth-test", "scenes": [
            {"scene": 1, "prompt": "No render"}
        ]}
        self.assertEqual(
            self.client.post("/api/free-worker/tasks", json=payload).status_code,
            401,
        )
        self.assertEqual(
            self.client.get("/api/free-worker/jobs/auth-test").status_code,
            401,
        )


if __name__ == "__main__":
    unittest.main()
