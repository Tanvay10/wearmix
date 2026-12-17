import asyncio
import logging
import time

from app.config import get_settings
from app.logging_config import configure_logging
from app.services.background_removal import initialize_provider
from app.services.image_temp import cleanup_stale_image_tempdirs
from app.workers.background_removal import remove_item_background_job
from app.workers.garment_extraction import extract_garment_cutout_job
from app.workers.db import close_db, init_db
from app.workers.queues import IMAGE_QUEUE
from app.workers.rotation import rotate_item_image_job
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)


async def startup(ctx: dict) -> None:
    configure_logging(get_settings())
    cleanup_stale_image_tempdirs()
    logger.info("Image worker starting up...")
    await init_db(ctx)

    # The Docker image contains no model weights. Initialize the one
    # process-wide rembg session here: rembg downloads the configured model
    # into REMBG_HOME only if it is missing, and every later job reuses this
    # session. Run it off the event loop because first-run download/session
    # creation is blocking. A failure is logged rather than hiding the worker:
    # providers retry initialization (still under the singleton lock) on use.
    started = time.monotonic()
    logger.info("Initializing background-removal provider...")
    try:
        provider = await asyncio.to_thread(initialize_provider)
    except Exception:
        logger.exception(
            "Background-removal provider initialization failed; first job will retry"
        )
    else:
        logger.info(
            "Background-removal provider initialized provider=%s duration_seconds=%.1f",
            type(provider).__name__,
            time.monotonic() - started,
        )


async def shutdown(ctx: dict) -> None:
    logger.info("Image worker shutting down...")
    await close_db(ctx)


class ImageWorkerSettings:
    """Local image work, kept off arq:tagging.

    Rotation and background removal are deterministic Pillow/rembg operations
    with no external AI call, and a bulk batch of them can run to hundreds of
    jobs. Sharing arq:tagging meant one such batch blocked every AI tagging job
    behind it, because that queue drains oldest-first at a concurrency of one.
    """

    functions = [
        rotate_item_image_job,
        remove_item_background_job,
        extract_garment_cutout_job,
    ]

    on_startup = startup
    on_shutdown = shutdown

    redis_settings = get_redis_settings()

    max_jobs = get_settings().image_worker_concurrency
    job_timeout = get_settings().image_job_timeout
    # Both jobs catch their own failures and record an error status, so arq
    # never sees a raised exception to retry. Re-running a failed deterministic
    # image op would just reproduce the same failure.
    max_tries = 1
    health_check_interval = 30
    allow_abort_jobs = True

    queue_name = IMAGE_QUEUE
