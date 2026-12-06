#!/bin/sh
# DABBER AI — container entrypoint.
# 1) create/migrate the schema, 2) seed plans + platform admin,
# 3) start the Telegram bot in polling mode (same container), 4) serve the API.
set -eu

echo "[start] env=${ENV:-development} database=${DATABASE_URL:-<default>}"

# Schema. On SQLite the models are created directly; on PostgreSQL Alembic owns
# the schema, so both paths are handled inside the CLI command.
python -m app.cli init-db

# Idempotent: safe to run on every boot.
python -m app.cli seed

# Hosted demo: creates the owner account only when DEMO_EMAIL is set.
python -m app.cli demo-login

# The Telegram bot has to live in this container: free hosts give one process.
# Polling (not webhook) means it needs no public URL and no extra service.
if [ -n "${TELEGRAM_BOT_TOKEN:-}" ]; then
  echo "[start] telegram bot: polling in background"
  python -m app.bot.main &
  BOT_PID=$!
  trap 'kill "$BOT_PID" 2>/dev/null || true' INT TERM
else
  echo "[start] telegram bot: skipped (TELEGRAM_BOT_TOKEN not set)"
fi

# Render (and most PaaS) inject PORT and expect a bind on 0.0.0.0.
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips="*"
