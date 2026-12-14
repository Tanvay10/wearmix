import logging
import shutil
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)
TEMP_PREFIX = "wearmix-image-"


def cleanup_stale_image_tempdirs() -> int:
    """Remove abandoned per-image temp directories before a process accepts work."""
    temp_root = Path(tempfile.gettempdir()).resolve()
    removed = 0
    for candidate in temp_root.glob(f"{TEMP_PREFIX}*"):
        try:
            if candidate.is_symlink() or not candidate.is_dir():
                continue
            resolved = candidate.resolve()
            if not resolved.is_relative_to(temp_root):
                continue
            shutil.rmtree(resolved)
            removed += 1
        except FileNotFoundError:
            continue
        except OSError as exc:
            logger.warning("Could not remove stale image temp directory (%s)", type(exc).__name__)
    if removed:
        logger.info("Removed %d abandoned image temp directories", removed)
    return removed
