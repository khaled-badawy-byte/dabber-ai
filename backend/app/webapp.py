"""Serve the built Mini App from the API process (single-service deployments).

In a one-container deployment there is no nginx in front of the API, so the API
serves the Vite build itself. When no build is present the app stays API-only
and behaves exactly as before.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

log = logging.getLogger("dabber.webapp")

DEFAULT_DIST = Path(__file__).resolve().parent.parent / "frontend_dist"
RESERVED_PREFIXES = ("api/", "uploads/", "docs", "redoc", "openapi.json")


def frontend_dir() -> Path | None:
    raw = os.getenv("FRONTEND_DIST")
    dist = Path(raw) if raw else DEFAULT_DIST
    return dist if (dist / "index.html").is_file() else None


def mount_frontend(app: FastAPI) -> bool:
    """Attach the SPA routes. Returns False when there is no build to serve."""
    dist = frontend_dir()
    if dist is None:
        log.info("no frontend build found; running API-only")
        return False

    root = dist.resolve()

    @app.get("/", include_in_schema=False)
    def index():  # pragma: no cover - static asset
        return FileResponse(root / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):  # pragma: no cover - static asset
        if full_path.startswith(RESERVED_PREFIXES):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(root)):
            return FileResponse(candidate)
        # Client-side routes (React Router) all fall back to index.html.
        return FileResponse(root / "index.html")

    log.info("serving Mini App from %s", root)
    return True
