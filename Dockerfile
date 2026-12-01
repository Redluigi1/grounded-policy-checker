FROM python:3.11-slim

WORKDIR /app
ENV HF_HUB_DISABLE_XET=1 \
    HF_HUB_DOWNLOAD_TIMEOUT=90 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY checker.py cli.py examples.py model_backend.py ./
RUN python -c "from model_backend import load_verifier; load_verifier('nli')"

COPY eval/ ./eval/
ENTRYPOINT ["python", "cli.py"]
