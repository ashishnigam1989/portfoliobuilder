"""ARQ WorkerSettings. Cron stays empty so M0 cannot mutate product data."""

from typing import ClassVar

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.telemetry import configure_telemetry
from app.worker.tasks import noop_health_task


async def startup(_ctx: dict[str, object]) -> None:
    settings = get_settings()
    configure_logging(settings)
    configure_telemetry(settings)


class WorkerSettings:
    functions: ClassVar[list[object]] = [noop_health_task]
    cron_jobs: ClassVar[list[object]] = []
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_queue_url)
    max_tries = 1
    job_timeout = 30
