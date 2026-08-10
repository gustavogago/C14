FROM python:3.10-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml ./backend/pyproject.toml
COPY frontend/pyproject.toml ./frontend/pyproject.toml
RUN uv sync --frozen --no-dev --package dealflow-frontend

COPY frontend ./frontend

WORKDIR /app/frontend

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 3000

CMD ["python", "app.py"]
