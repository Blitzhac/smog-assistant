from __future__ import annotations

import os
from urllib.parse import urlparse

from arq.connections import RedisSettings
from arq.cron import cron

from .tasks import check_household_alerts, refresh_delhi_seed_grid


def _redis_settings() -> RedisSettings:
    parsed = urlparse(os.getenv("REDIS_URL", "redis://redis:6379/0"))
    return RedisSettings(host=parsed.hostname or "redis", port=parsed.port or 6379)


class WorkerSettings:
    functions = [refresh_delhi_seed_grid, check_household_alerts]
    cron_jobs = [
        cron(refresh_delhi_seed_grid, minute={0, 30}),
        cron(check_household_alerts, minute={0, 15, 30, 45}),
    ]
    redis_settings = _redis_settings()