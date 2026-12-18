# Optional GPU inference service for Before You Buy (Leffa virtual try-on).
# NOT built by default: enable with the `vton-gpu` compose profile on a host
# with an NVIDIA GPU + nvidia-container-toolkit. The main backend image
# never installs torch/diffusers for try-on.
FROM nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 python3.11-venv git libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/leffa

ARG LEFFA_REF=main
RUN git clone --depth 1 --branch ${LEFFA_REF} https://github.com/franciszzj/Leffa.git .

RUN python3.11 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt fastapi uvicorn

ENV PATH=/opt/venv/bin:$PATH \
    LEFFA_CKPTS_DIR=/opt/leffa/ckpts \
    HF_HOME=/opt/leffa/ckpts/.hf-cache

COPY server.py /opt/server.py

EXPOSE 8000
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "/opt"]
