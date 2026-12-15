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
COPY requirements.txt requirements-extras.txt ./
# PyPI metadata and large binary wheels can be slow to fetch on EC2/desktop Docker
# networks. Raise pip's short default timeout and retry transient connection stalls.
ENV PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10
RUN python -m pip install --no-cache-dir --retries 10 --timeout 120 \
    -r requirements.txt -r requirements-extras.txt

# REMBG_HOME is outside /root because the app runs as non-root uids. When enabled, model weights
# are baked into baked/ and linked from models/, so a mounted volume cannot hide them. The EC2
# deployment skips this memory- and disk-intensive step while its image worker is disabled; rembg
# can download the model into its persistent volume if that worker is enabled later.
# models/ and the numba cache stay writable across PUID remapping.
ARG BG_REMOVAL_MODEL=u2net
ARG BAKE_REMBG_MODEL=true
ENV REMBG_HOME=/opt/rembg \
    NUMBA_CACHE_DIR=/opt/numba_cache \
    NUMBA_CPU_NAME=generic
RUN if [ "$BAKE_REMBG_MODEL" = "true" ]; then \
        python -c "from rembg import new_session; new_session('$BG_REMOVAL_MODEL')" \
        && mv /opt/rembg/models /opt/rembg/baked \
        && mkdir -m 1777 /opt/rembg/models \
        && ln -s /opt/rembg/baked/* /opt/rembg/models/ \
        && chmod -R a+rX /opt/rembg/baked \
        && chmod -R a+rwX /opt/numba_cache; \
    else \
        mkdir -m 1777 -p /opt/rembg/models /opt/numba_cache; \
    fi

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
