"""Zero-cost CPU renderer for IRISSA tasks.

This is a text-led motion-card renderer, not a generative character/video model.
It uses Pillow + FFmpeg locally; no hosted generation API, vidIQ, or paid credits.
"""
import argparse
import os
import subprocess
import tempfile
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
DEFAULT_SECONDS = 6


def font_path():
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    return next((p for p in candidates if Path(p).exists()), None)


def wrap_text(text, draw, font, max_width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or ["ASAI"]


def make_card(text, scene_number, output_path):
    image = Image.new("RGB", (WIDTH, HEIGHT), (13, 19, 36))
    pixels = image.load()
    for y in range(HEIGHT):
        blend = y / HEIGHT
        color = (int(13 + 16 * blend), int(19 + 8 * blend), int(36 + 30 * blend))
        for x in range(WIDTH):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image)
    path = font_path()
    font = ImageFont.truetype(path, 64) if path else ImageFont.load_default()
    small = ImageFont.truetype(path, 34) if path else ImageFont.load_default()
    draw.rounded_rectangle((70, 90, 1010, 260), radius=42, outline=(232, 190, 90), width=5)
    draw.text((115, 145), "ASAI  •  MALLANNA & FRIENDS", font=small, fill=(245, 211, 135))
    draw.text((90, 390), f"SCENE {scene_number:02d}", font=small, fill=(145, 194, 255))

    lines = wrap_text(text, draw, font, 880)
    line_height = 94
    total_height = len(lines) * line_height
    y = max(520, (HEIGHT - total_height) // 2)
    for line in lines[:12]:
        draw.text((100, y), line, font=font, fill=(255, 255, 255), stroke_width=1, stroke_fill=(15, 20, 35))
        y += line_height

    draw.rounded_rectangle((70, 1630, 1010, 1785), radius=36, fill=(31, 44, 68), outline=(90, 130, 180), width=3)
    draw.text((115, 1680), "FOLLOW  •  COMMENT  •  SHARE", font=small, fill=(220, 230, 245))
    image.save(output_path, quality=92)


def render_task(task, workdir, seconds=DEFAULT_SECONDS):
    if not shutil_which("ffmpeg"):
        raise RuntimeError("ffmpeg is required on the worker host")
    scene = int(task["scene"])
    prompt = str(task.get("prompt") or "ASAI").strip()[:1200]
    card = Path(workdir) / f"scene_{scene:02d}.png"
    output = Path(workdir) / f"scene_{scene:02d}.mp4"
    make_card(prompt, scene, card)
    command = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(card),
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(seconds), "-r", "30", "-vf", "scale=1080:1920,format=yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
        "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart",
        str(output),
    ]
    subprocess.run(command, check=True, capture_output=True, timeout=180)
    return output


def shutil_which(name):
    from shutil import which
    return which(name)


def run_worker(api_url, token, worker_id, interval, once=False):
    headers = {"Authorization": f"Bearer {token}"}
    while True:
        response = requests.post(
            f"{api_url.rstrip('/')}/api/free-worker/claim",
            headers=headers, json={"worker_id": worker_id}, timeout=30,
        )
        response.raise_for_status()
        task = response.json().get("task")
        if not task:
            if once:
                return
            time.sleep(interval)
            continue

        with tempfile.TemporaryDirectory(prefix="irissa-render-") as folder:
            try:
                output = render_task(task, folder)
                with output.open("rb") as stream:
                    completed = requests.post(
                        f"{api_url.rstrip('/')}/api/free-worker/tasks/{task['id']}/complete",
                        headers=headers,
                        files={"file": (output.name, stream, "video/mp4")},
                        timeout=240,
                    )
                completed.raise_for_status()
                print({"task_id": task["id"], "status": "completed", "qa": completed.json(),
                       "renderer": "pillow_ffmpeg_text_card", "audio": "silent"})
            except Exception as exc:
                print({"task_id": task.get("id"), "status": "failed", "error": str(exc)[:500]})
                raise
        if once:
            return


def main():
    parser = argparse.ArgumentParser(description="IRISSA free CPU text-card renderer")
    parser.add_argument("--once", action="store_true", help="claim at most one task")
    args = parser.parse_args()
    api_url = os.getenv("IRISSA_API_URL", "").strip()
    token = os.getenv("FREE_WORKER_TOKEN", "").strip()
    if not api_url or not token:
        raise SystemExit("Set IRISSA_API_URL and FREE_WORKER_TOKEN in the worker environment.")
    run_worker(api_url, token, os.getenv("IRISSA_WORKER_ID", "irissa-cpu-worker"),
               max(2, int(os.getenv("IRISSA_POLL_SECONDS", "10"))), once=args.once)


if __name__ == "__main__":
    main()
