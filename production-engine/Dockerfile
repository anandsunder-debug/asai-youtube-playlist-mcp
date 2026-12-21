FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py control_loop.py evolution_engine.py evolution_map.html gemini_script_video.py free_worker.py free_cpu_worker.py automated_pipeline.py irissa_script.py .
ENV DATA_DIR=/app/data
EXPOSE 10000
CMD ["sh","-c","uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]
