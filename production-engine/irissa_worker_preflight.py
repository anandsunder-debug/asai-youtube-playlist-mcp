"""Preflight checks for the IRISSA GitHub Actions CPU worker.

This command validates configuration and local dependencies without claiming a
queue task or making network requests. It never prints secret values.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from urllib.parse import urlparse


def main() -> int:
    api_url = os.getenv("IRISSA_API_URL", "").strip()
    token = os.getenv("FREE_WORKER_TOKEN", "").strip()

    checks = {
        "api_url_configured": bool(api_url),
        "worker_token_configured": bool(token),
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "requests_installed": importlib.util.find_spec("requests") is not None,
        "pillow_installed": importlib.util.find_spec("PIL") is not None,
    }

    valid_url = False
    if api_url:
        parsed = urlparse(api_url)
        valid_url = parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    checks["api_url_valid"] = valid_url

    report = {
        "component": "IRISSA free CPU worker",
        "status": "ready" if all(checks.values()) else "blocked",
        "checks": checks,
        "next_step": (
            "Worker preflight passed; safe to claim one queued scene."
            if all(checks.values())
            else "Configure missing GitHub variables/secrets or install missing dependencies."
        ),
    }
    print(json.dumps(report, indent=2))

    if not all(checks.values()):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
