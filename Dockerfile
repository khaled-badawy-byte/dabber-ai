# DABBER AI — single image: React Mini App + FastAPI API + Telegram bot.
# One container, one URL. The API serves the built Mini App itself, so there is
# no nginx and no cross-service CORS in this deployment.

# ---------- stage 1: build the Mini App ----------
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---------- stage 2: runtime ----------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENV=production \
    DATABASE_URL=sqlite:////app/data/dabber.db \
    UPLOAD_DIR=/app/data/uploads \
    FRONTEND_DIST=/app/frontend_dist \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=web /web/dist ./frontend_dist
COPY deploy/start.sh ./start.sh

RUN chmod +x ./start.sh \
    && mkdir -p /app/data/uploads \
    && useradd -m dabber \
    && chown -R dabber:dabber /app
USER dabber

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD curl -fsS "http://localhost:${PORT}/api/v1/health" || exit 1

CMD ["./start.sh"]
