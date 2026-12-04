# FranchiseOps AI (Milestone 4) container image.
#
# Base: python:3.10-slim. The PyTorch CUDA wheel already ships its own CUDA 12.4 and cuDNN
# libraries (nvidia-* pip packages), so an nvidia/cuda base image would only add a second copy.
# The GPU driver itself is provided by Docker at run time (`gpus` in docker-compose.yml).
#
#   GPU (default): docker compose up --build -d
#   CPU only:      docker compose -f docker-compose.yml -f docker-compose.cpu.yml up --build -d
FROM python:3.10-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Kolkata

# tzdata: the app runs on India Standard Time. libgomp1: OpenMP for PyTorch / scikit-learn.
# libglib2.0-0 + libgl1: matplotlib / Pillow image backends used by the PDF reports.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl tzdata libgomp1 libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*

# CUDA build by default; the CPU override passes TORCH_INDEX=https://download.pytorch.org/whl/cpu
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu124
RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install --index-url ${TORCH_INDEX} torch==2.5.1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install -r /app/requirements.txt

COPY app/ /app/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
# sed: the entrypoint must have Linux line endings even when the repo was checked out on Windows
RUN sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /data /models/huggingface \
    && python -m compileall -q /app

EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
