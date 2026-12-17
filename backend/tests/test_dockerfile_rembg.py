import re
from pathlib import Path

import pytest
import yaml

from app.config import Settings

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
DOCKERIGNORE = DOCKERFILE.with_name(".dockerignore")


def _dockerfile_text():
    return DOCKERFILE.read_text()


def _instructions():
    joined = re.sub(r"\\\n", " ", _dockerfile_text())
    lines = [line.strip() for line in joined.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def _env_index(name):
    for index, line in enumerate(_instructions()):
        if line.startswith("ENV "):
            match = re.search(rf"(?:^ENV |\s){name}=(\S+)", line)
            if match:
                return index, match.group(1)
    return None, None


def test_dockerfile_never_initializes_rembg_at_build_time():
    text = _dockerfile_text()

    assert "new_session" not in text
    assert "BAKE_REMBG_MODEL" not in text
    assert not re.search(r"^ARG BG_REMOVAL_MODEL=", text, re.MULTILINE)


def test_rembg_cache_is_outside_any_home_directory():
    _, rembg_home = _env_index("REMBG_HOME")

    assert rembg_home, "Dockerfile must pin REMBG_HOME so every uid reads the same model cache"
    assert not rembg_home.startswith(("/root", "/home", "~"))


def test_model_cache_directories_are_prepared_without_downloading():
    instructions = _instructions()

    assert any(
        line.startswith("RUN ")
        and "/opt/rembg/models" in line
        and "/opt/numba_cache" in line
        and "1777" in line
        for line in instructions
    ), "the build may create the runtime cache directories, but must not populate them"


def test_ec2_services_never_bake_the_rembg_model():
    compose = Path(__file__).resolve().parents[2] / "docker-compose.ec2.yml"
    if not compose.exists():
        pytest.skip("docker-compose.ec2.yml is not available in this environment")
    config = yaml.safe_load(compose.read_text())

    for service_name in ("backend", "worker", "image-worker"):
        service = config["services"][service_name]
        build_args = service.get("build", {}).get("args", {}) or {}
        assert "BAKE_REMBG_MODEL" not in build_args

    for service_name in ("worker", "image-worker"):
        assert "profiles" not in config["services"][service_name]


def test_numba_cache_is_configured_portably():
    _, cache_dir = _env_index("NUMBA_CACHE_DIR")
    _, cpu_name = _env_index("NUMBA_CPU_NAME")

    # numba keys cache entries by host CPU, and CI on one runner cannot notice a miss on another
    assert cpu_name == "generic"
    assert cache_dir and not cache_dir.startswith(("/root", "/home", "~", "/tmp"))


@pytest.mark.parametrize("compose_name", ["docker-compose.yml", "docker-compose.prod.yml"])
def test_compose_passes_the_model_and_persists_its_cache(compose_name):
    compose = Path(__file__).resolve().parents[2] / compose_name
    if not compose.exists():
        pytest.skip(f"{compose_name} is not available in this environment")
    config = yaml.safe_load(compose.read_text())
    worker = config["services"]["image-worker"]
    _, rembg_home = _env_index("REMBG_HOME")

    match = re.fullmatch(
        r"\$\{BG_REMOVAL_MODEL:-([^}]+)\}", worker["environment"].get("BG_REMOVAL_MODEL", "")
    )

    assert match, f"{compose_name} must pass BG_REMOVAL_MODEL to image-worker with a default"
    assert match.group(1) == Settings.model_fields["bg_removal_model"].default
    # A model picked at runtime is downloaded into the volume once instead of into a container
    # layer that recreation discards
    assert f"rembg_models:{rembg_home}/models" in worker["volumes"]
    assert "rembg_models" in config["volumes"]


@pytest.mark.parametrize("pattern", [".env", ".env.*", ".venv", "**/__pycache__"])
def test_build_context_leaves_out_secrets_and_local_state(pattern):
    # `COPY . .` would otherwise bake a developer's .env and virtualenv into the image
    assert DOCKERIGNORE.exists(), "backend/.dockerignore must exist"
    assert pattern in DOCKERIGNORE.read_text().split()
