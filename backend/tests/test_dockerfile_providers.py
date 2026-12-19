from pathlib import Path

import pytest
import yaml

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
DOCKERIGNORE = DOCKERFILE.with_name(".dockerignore")
REQUIREMENTS_EXTRAS = DOCKERFILE.with_name("requirements-extras.txt")
REPO_ROOT = Path(__file__).resolve().parents[2]


def _dockerfile_text():
    return DOCKERFILE.read_text()


def test_dockerfile_never_initializes_rembg_at_build_time():
    text = _dockerfile_text()
    assert "new_session" not in text
    assert "BAKE_REMBG_MODEL" not in text


def test_dockerfile_prepares_persistent_rembg_cache():
    text = _dockerfile_text()
    assert "REMBG_HOME=/opt/rembg" in text
    assert "/opt/rembg/models" in text
    assert "NUMBA_CACHE_DIR=/opt/numba_cache" in text


def test_rembg_dependency_is_restored():
    assert "rembg[cpu]" in REQUIREMENTS_EXTRAS.read_text()


def _package_lines(path):
    return [
        line.strip().lower()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def test_parsing_stacks_are_split_and_onnx_is_torch_free():
    onnx = "\n".join(_package_lines(DOCKERFILE.with_name("requirements-parsing-onnx.txt")))
    py = "\n".join(_package_lines(DOCKERFILE.with_name("requirements-parsing-py.txt")))

    assert "onnxruntime" in onnx
    for heavy in ("torch", "transformers", "sentencepiece"):
        assert heavy not in onnx, heavy
    # OpenCV appears in exactly one requirements file (the production onnx stack).
    assert onnx.count("opencv") == 1
    assert "opencv" not in py
    assert "torch==" in py
    assert "transformers==" in py
    assert "sentencepiece" in py
    # OpenCV is installed exactly once, via rembg.
    assert "opencv" not in py.lower()


def test_dockerfile_installs_one_stack_and_never_reinstalls_opencv():
    text = _dockerfile_text()
    assert "HUMAN_PARSING_STACK=none" in text
    assert "requirements-parsing-onnx.txt" in text
    assert "requirements-parsing-py.txt" in text
    assert "--force-reinstall" not in text
    # Comments may mention it, but no install line does.
    assert "pip install" not in "\n".join(
        line for line in text.splitlines() if "opencv" in line
    )


def _load_compose(name):
    compose = REPO_ROOT / name
    if not compose.exists():
        pytest.skip(f"{name} is not available in this environment")
    return yaml.safe_load(compose.read_text())


def test_ec2_image_worker_has_persistent_model_volume_and_rembg_default():
    config = _load_compose("docker-compose.ec2.yml")
    env = config["services"]["backend"]["environment"]

    assert env["BACKGROUND_REMOVAL_PROVIDER"] == "${BACKGROUND_REMOVAL_PROVIDER:-rembg}"
    assert env["HUMAN_PARSING_PROVIDER"] == "${HUMAN_PARSING_PROVIDER:-schp}"
    assert env["EMBEDDING_PROVIDER"] == "${EMBEDDING_PROVIDER:-disabled}"
    assert env["BG_REMOVAL_MODEL"] == "${BG_REMOVAL_MODEL:-u2net}"
    assert "clearbackdrop.com/api/v1/remove-background" in env["CLEARBACKDROP_API_URL"]

    worker = config["services"]["image-worker"]
    volumes = [str(v) for v in worker.get("volumes") or []]
    assert "rembg_models:/opt/rembg/models" in volumes
    assert "rembg_models" in (config.get("volumes") or {})

    for service_name in ("backend", "worker", "image-worker"):
        service = config["services"][service_name]
        if isinstance(service.get("build"), dict):
            assert "BAKE_REMBG_MODEL" not in (service["build"].get("args") or {})
    for service_name in ("worker", "image-worker"):
        assert "profiles" not in config["services"][service_name]


@pytest.mark.parametrize("compose_name", ["docker-compose.yml", "docker-compose.prod.yml"])
def test_base_composes_mount_model_volume_on_image_worker(compose_name):
    config = _load_compose(compose_name)
    worker = config["services"]["image-worker"]
    volumes = [str(v) for v in worker.get("volumes") or []]

    raw = (REPO_ROOT / compose_name).read_text()
    assert "${BACKGROUND_REMOVAL_PROVIDER:-rembg}" in raw
    assert "rembg_models:/opt/rembg/models" in volumes
    assert "rembg_models" in (config.get("volumes") or {})
    assert "BAKE_REMBG_MODEL" not in raw


@pytest.mark.parametrize("pattern", [".env", ".env.*", ".venv", "**/__pycache__"])
def test_build_context_leaves_out_secrets_and_local_state(pattern):
    # `COPY . .` would otherwise bake a developer's .env and virtualenv into the image
    assert DOCKERIGNORE.exists(), "backend/.dockerignore must exist"
    assert pattern in DOCKERIGNORE.read_text().split()
