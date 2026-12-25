# Backend image: used for the API and the worker (the worker overrides the command).
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /srv

# Dependencies first, so this layer is cached until pyproject.toml / uv.lock change.
# On Linux this installs the CPU-only PyTorch (see pyproject.toml): the reranker runs inside this image.
COPY pyproject.toml uv.lock ./
# --no-cache: do not leave uv's download cache in the image (it was 1.5 GB of dead weight).
RUN uv sync --frozen --no-dev --no-install-project --no-cache

COPY app ./app
COPY scripts ./scripts

# HF_HOME: where the reranker model is downloaded on first start; a volume keeps it across restarts.
ENV PATH="/srv/.venv/bin:$PATH" UPLOAD_DIR=/data/uploads HF_HOME=/data/hf
RUN useradd --system --uid 10001 app && mkdir -p /data/uploads /data/hf && chown -R app /data
USER app
EXPOSE 8000
# Create / update the database tables first (it does nothing when they are up to date), then serve.
# `exec` makes uvicorn the main process, so it receives the stop signal.
CMD ["sh", "-c", "python -m app.migration && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
