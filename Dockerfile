FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    WARROOM_HOST=0.0.0.0 \
    WARROOM_PORT=8080 \
    WARROOM_WEB_DIR=/app/web

WORKDIR /app

# Create unprivileged runtime user
RUN useradd --create-home --shell /usr/sbin/nologin warroom

COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
COPY web/ ./web/
COPY n8n_workflows/ ./n8n_workflows/

RUN chown -R warroom:warroom /app
USER warroom

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=3)" || exit 1

CMD ["python3", "-m", "commerce_warroom.server"]
