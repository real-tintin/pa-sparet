# syntax=docker/dockerfile:1
# Keep these versions in step with mise.toml.

FROM --platform=$BUILDPLATFORM node:24-slim AS frontend
WORKDIR /build
RUN npm install --global pnpm@12.29.0
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY frontend/package.json frontend/
COPY e2e/package.json e2e/
RUN pnpm install --frozen-lockfile --filter frontend
COPY frontend frontend
RUN pnpm --filter frontend build

FROM python:3.13-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim
RUN useradd --uid 1000 --no-create-home sparet && install -d -o sparet -g sparet /data
COPY --from=backend /app/.venv /app/.venv
COPY --from=frontend /build/frontend/dist /app/static
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 DATA_DIR=/data STATIC_DIR=/app/static
USER sparet
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --start-interval=500ms \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"]
# One worker on purpose: the running game lives in its memory.
CMD ["uvicorn", "sparet.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--no-access-log", "--ws-max-size", "65536", \
     "--ws-ping-interval", "8", "--ws-ping-timeout", "8", "--timeout-graceful-shutdown", "3"]
