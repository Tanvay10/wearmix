import re
from pathlib import Path

import pytest
import yaml

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
DOCKERIGNORE = DOCKERFILE.with_name(".dockerignore")
REPO_ROOT = Path(__file__).resolve().parents[2]


def _dockerfile_text():
    return DOCKERFILE.read_text()


def test_dockerfile_has_no_local_model_anywhere():
    text = _dockerfile_text().lower()
    assert "rembg" not in text
    assert "new_session" not in text
    assert "onnx" not in text


def test_dockerfile_has_no_model_cache_env_or_dirs():
    text = _dockerfile_text()
    assert "REMBG_HOME" not in text
    assert "NUMBA_CACHE_DIR" not in text
    assert "/opt/rembg" not in text


def _load_compose(name):
    compose = REPO_ROOT / name
    if not compose.exists():
        pytest.skip(f"{name} is not available in this environment")
    return yaml.safe_load(compose.read_text())


def test_ec2_uses_clearbackdrop_only_without_local_model_volume():
    config = _load_compose("docker-compose.ec2.yml")
    env = config["services"]["backend"]["environment"]

    assert env["BACKGROUND_REMOVAL_PROVIDER"] == "clearbackdrop"
    assert env["CLEARBACKDROP_MODEL"] == "${CLEARBACKDROP_MODEL:-fast}"
    assert "clearbackdrop.com/api/v1/remove-background" in env["CLEARBACKDROP_API_URL"]

    for service_name in ("backend", "worker", "image-worker"):
        service = config["services"][service_name]
        volumes = service.get("volumes") or []
        assert not any("rembg" in str(v) for v in volumes), service_name
        if isinstance(service.get("build"), dict):
            assert "BAKE_REMBG_MODEL" not in (service["build"].get("args") or {})
    assert "rembg_models" not in (config.get("volumes") or {})


@pytest.mark.parametrize("compose_name", ["docker-compose.yml", "docker-compose.prod.yml"])
def test_base_composes_use_clearbackdrop_without_local_model(compose_name):
    config = _load_compose(compose_name)
    worker = config["services"]["image-worker"]
    volumes = worker.get("volumes") or []

    raw = (REPO_ROOT / compose_name).read_text()
    assert "BACKGROUND_REMOVAL_PROVIDER: clearbackdrop" in raw
    assert "rembg" not in raw.lower()
    assert not any("rembg" in str(v) for v in volumes)
    assert "rembg_models" not in (config.get("volumes") or {})


@pytest.mark.parametrize("pattern", [".env", ".env.*", ".venv", "**/__pycache__"])
def test_build_context_leaves_out_secrets_and_local_state(pattern):
    # `COPY . .` would otherwise bake a developer's .env and virtualenv into the image
    assert DOCKERIGNORE.exists(), "backend/.dockerignore must exist"
    assert pattern in DOCKERIGNORE.read_text().split()
