FROM cgr.dev/chainguard/python:latest-dev AS builder
WORKDIR /app
RUN pip install uv
COPY pyproject.toml .
COPY uv.lock .
RUN uv sync --frozen --no-dev
RUN mkdir -p /app/data && chown 65532:65532 /app/data

FROM cgr.dev/chainguard/python:latest
WORKDIR /app
COPY --from=builder --chown=65532:65532 /app/data /data
COPY --from=builder /app/.venv /app/.venv
COPY src/ /app/src/
ENV PATH="/app/.venv/bin:$PATH"
ENV DATABASE_PATH=/data/teambot.sqlite3
USER 65532
VOLUME ["/data"]
ENTRYPOINT ["python", "src/main.py"]
