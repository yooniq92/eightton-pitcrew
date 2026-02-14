FROM python:3.12-slim

RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock* README.md* ./
COPY src/ ./src/
RUN uv venv --clear /app/.venv && \
    . /app/.venv/bin/activate && \
    uv pip install -e . --no-cache

RUN mkdir -p /workspace
EXPOSE 8080

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
CMD ["/entrypoint.sh"]
