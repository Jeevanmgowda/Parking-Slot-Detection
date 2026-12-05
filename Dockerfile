# Single-container deploy: builds the React app, then runs detector + Flask together.
# CI builds this image on every push (job `docker`); it is not run in CI.
# Mount or copy a demo video to data/demo.mp4 and your slots to data/slots.json (or pass SOURCE=<path>).
FROM node:20.19-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 curl \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /web/dist ./frontend/dist
# run as an unprivileged user; it only needs to write data/ and simulation/results/
RUN useradd --create-home --uid 10001 app \
 && mkdir -p data simulation/results \
 && chown -R app:app data simulation/results
USER app
RUN python -m simulation.simulate --n-slots 24
ENV PORT=8000 HOST=0.0.0.0 YOLO_CONFIG_DIR=/tmp/ultralytics
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PORT}/api/health" || exit 1
CMD ["sh", "-c", "python -m detector.run_detector --source ${SOURCE:-data/demo.mp4} --slots data/slots.json --realtime --imgsz 640 --stride 2 & exec gunicorn -w 1 --threads 8 -b ${HOST}:${PORT} backend.app:app"]
