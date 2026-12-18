#!/bin/sh
set -e

# Models are downloaded at runtime into this cache, never baked into the image. Older
# images seeded the volume with symlinks into /opt/rembg/baked; remove dangling links so
# rembg can create/download the real model directory. Skipped when the dir is not
# writable, e.g. a read-only mount. Failures only warn, because a stale cache entry must
# not keep the worker from starting.
remove_dangling_model_links() {
    home="${REMBG_HOME:-/opt/rembg}"
    if [ ! -d "$home/models" ] || [ ! -w "$home/models" ]; then
        return 0
    fi
    for entry in "$home/models"/*; do
        if [ -L "$entry" ] && [ ! -e "$entry" ]; then
            rm -f "$entry" ||
                echo "warning: cannot remove stale model link $entry; delete it, or background removal with that model fails" >&2
        fi
    done
}

if [ "$(id -u)" = "0" ]; then
    PUID="${PUID:-1000}"
    PGID="${PGID:-1000}"

    if [ "$PGID" != "$(id -g appuser)" ]; then
        groupmod -o -g "$PGID" appuser
    fi
    if [ "$PUID" != "$(id -u appuser)" ]; then
        usermod -o -u "$PUID" appuser
    fi

    for dir in /data/wardrobe /data/uploads; do
        # chown only on ownership mismatch so large wardrobes don't pay a
        # recursive chown on every container start
        if [ -d "$dir" ] && [ "$(stat -c %u "$dir")" != "$PUID" ]; then
            chown -R appuser:appuser "$dir"
        fi
    done

    remove_dangling_model_links
    # rembg saves a model 0600 in a 0755 dir owned by the uid that downloaded it, so after a PUID
    # change a persisted model is unreadable and an interrupted download cannot be resumed.
    # -h changes a link itself, never the file it points to.
    models="${REMBG_HOME:-/opt/rembg}/models"
    if [ -d "$models" ] && [ -w "$models" ]; then
        find -H "$models" -mindepth 1 ! -user "$PUID" -exec chown -h appuser:appuser {} + ||
            echo "warning: cannot hand $models to PUID $PUID" >&2
    fi

    exec gosu appuser "$@"
fi

remove_dangling_model_links
exec "$@"
