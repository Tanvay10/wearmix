from app.config import get_settings
from app.workers.image_worker import shutdown, startup
from app.workers.settings import get_redis_settings
from app.workers.virtual_tryon import process_virtual_tryon
from app.workers.queues import TRYON_QUEUE
from app.workers.virtual_tryon import process_virtual_tryon, recover_stale_virtual_tryon_jobs
from arq import cron


class VirtualTryOnWorkerSettings:
    """Dedicated queue so image generation cannot stall tagging or local image edits."""

    functions = [process_virtual_tryon]
    cron_jobs = [cron(recover_stale_virtual_tryon_jobs, minute={0, 10, 20, 30, 40, 50})]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = get_redis_settings()
    max_jobs = get_settings().virtual_tryon_concurrency
    job_timeout = get_settings().virtual_tryon_job_timeout
    max_tries = 1  # generation charges are user initiated; never auto-run them twice
    health_check_interval = 30
    allow_abort_jobs = True
    queue_name = TRYON_QUEUE
