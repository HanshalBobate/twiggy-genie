"""Production-config external MCP evaluation server wrapper (ENFORCE_OPEN_HOURS=True + frozen clock)."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.delivery import set_clock_for_tests  # noqa: E402

if __name__ == "__main__":
    assert settings.enforce_open_hours is True, "ENFORCE_OPEN_HOURS MUST remain True!"
    # Controlled frozen daytime IST clock (12:00 IST = 06:30 UTC) — zero weakening of open-hours enforcement
    set_clock_for_tests(lambda: datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc))
    port = int(os.getenv("PORT", "8029"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
