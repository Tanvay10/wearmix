#!/bin/sh
set -eu

# The image intentionally contains no model weights. This script verifies the
# runtime lifecycle instead: the image worker downloads the configured model
# into the persistent models volume on first initialization, reuses it on
# later starts (including offline), and the entrypoint clears stale links
# left behind by older baked-model images.

image="${1:?usage: check_rembg_image.sh <image>}"
uid=568
gid=568

model="$(docker run --rm --entrypoint python "$image" -c \
    'from app.config import Settings; print(Settings().bg_removal_model)')"
echo "configured model: $model"

# The image must not ship model weights.
file_count="$(docker run --rm --entrypoint sh "$image" -c \
    'find /opt/rembg/models -type f | wc -l')"
if [ "$file_count" != "0" ]; then
    echo "FAIL: image contains $file_count model file(s); the build must not bake the model" >&2
    exit 1
fi
echo "image contains no baked model files"

init='from app.services.background_removal import initialize_provider; initialize_provider()'

volumes=""
trap 'for v in $volumes; do docker volume rm -f "$v" >/dev/null; done' EXIT
new_volume() {
    v="rembg-check-$$-$1"
    docker volume create "$v" >/dev/null
    volumes="$volumes $v"
    echo "$v"
}

volume="$(new_volume lifecycle)"

echo "first initialization downloads the missing model into the volume"
docker run --rm -v "$volume:/opt/rembg/models" "$image" python -c "$init"
docker run --rm --network none -v "$volume:/opt/rembg/models" --entrypoint sh "$image" -c \
    'find /opt/rembg/models -name "*.onnx" -type f -print -quit | grep -q .'
echo "model persisted in the volume"

echo "later initialization reuses the cached model, no network"
docker run --rm --network none -v "$volume:/opt/rembg/models" "$image" python -c "$init"

echo "a stale dangling link from an older baked image is cleared by the entrypoint"
docker run --rm -v "$volume:/opt/rembg/models" --entrypoint sh "$image" -c \
    'ln -s /opt/rembg/baked/retired /opt/rembg/models/retired'
docker run --rm --network none -v "$volume:/opt/rembg/models" "$image" sh -c \
    'test ! -L /opt/rembg/models/retired'
docker run --rm --network none -v "$volume:/opt/rembg/models" "$image" python -c "$init"

echo "the cached model stays usable after a PUID/PGID remap"
docker run --rm --network none -e PUID="$uid" -e PGID="$gid" \
    -v "$volume:/opt/rembg/models" "$image" python -c "$init"

echo "all runtime rembg lifecycle checks passed"
