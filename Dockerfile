# Single-container deploy (UNTESTED here): builds the React app, then runs detector + Flask together.
# Put a demo video at data/demo.mp4 and your slots at data/slots.json before building (or mount them).
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /web/dist ./frontend/dist
RUN python -m simulation.simulate --n-slots 24
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "python -m detector.run_detector --source ${SOURCE:-data/demo.mp4} --slots data/slots.json --realtime --imgsz 640 --stride 2 & exec gunicorn -w 1 --threads 8 -b 0.0.0.0:${PORT} backend.app:app"]
