"""Development entry point: ``python run.py`` (configuration via APS_* env vars)."""

from __future__ import annotations

import uvicorn

from app.core.config import get_settings
from app.core.watchdog import start_parent_watchdog
from app.main import create_app


def main() -> None:
    settings = get_settings()
    app = create_app(settings)
    start_parent_watchdog(settings.parent_pid)
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
