FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
# ca-certificates is listed so a build takes Debian's current CA bundle even when the base image
# lags it: OIDC discovery and SMTP verify TLS against this store, not certifi.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    libpq-dev \
    curl \
    gosu \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt requirements-extras.txt requirements-parsing-onnx.txt requirements-parsing-py.txt ./
# PyPI metadata and large binary wheels can be slow to fetch on EC2/desktop Docker
# networks. Raise pip's short default timeout and retry transient connection stalls.
ENV PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10
RUN python -m pip install --no-cache-dir --retries 10 --timeout 120 \
    -r requirements.txt -r requirements-extras.txt

# Garment-parsing stack (image worker only), selected by HUMAN_PARSING_STACK:
#   onnx  - SCHP ATR-18 on onnxruntime (production EC2; ~small install)
#   torch - SegFormer / SigLIP2 dev stack (large PyTorch install, ~1.2GB)
#   none  - no parsing (API and worker images)
# Exactly one requirements file is installed; opencv-python-headless comes in
# once via rembg (requirements-extras), so it is never reinstalled here.
ARG HUMAN_PARSING_STACK=none
RUN case "$HUMAN_PARSING_STACK" in \
        onnx)  python -m pip install --no-cache-dir --retries 10 --timeout 120 -r requirements-parsing-onnx.txt ;; \
        torch) python -m pip install --no-cache-dir --retries 10 --timeout 120 -r requirements-parsing-py.txt ;; \
        none)  echo "No garment-parsing stack installed" ;; \
        *)     echo "Unknown HUMAN_PARSING_STACK: $HUMAN_PARSING_STACK" >&2; exit 1 ;; \
    esac

# REMBG_HOME is outside /root because the app runs as non-root uids. The image build
# intentionally does not download or initialize the rembg model: the image worker
# creates its one session at startup and downloads into the persistent models
# volume only when missing. models/ and the numba cache stay writable across PUID remapping.
ENV REMBG_HOME=/opt/rembg \
    NUMBA_CACHE_DIR=/opt/numba_cache \
    NUMBA_CPU_NAME=generic
RUN mkdir -m 1777 -p /opt/rembg/models /opt/numba_cache

# Copy application code
COPY . .

# Create non-root user and storage directory
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
RUN mkdir -p /data/wardrobe /data/uploads && chown -R appuser:appuser /data

# Entrypoint drops to appuser (remapped to PUID/PGID when set); when the
# container is started as a non-root uid (e.g. k8s runAsUser) it execs directly
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh
ENTRYPOINT ["/docker-entrypoint.sh"]

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
