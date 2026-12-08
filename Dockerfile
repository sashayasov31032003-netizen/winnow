# syntax=docker/dockerfile:1

# 1. Собираем React-интерфейс.
FROM node:20-alpine AS frontend
WORKDIR /build/web/frontend
COPY web/frontend/package.json web/frontend/package-lock.json ./
RUN npm ci
COPY web/frontend/ ./
RUN npm run build

# 2. Python-сервер с уже собранным интерфейсом.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    WINNOW_DB_URL=sqlite:////data/winnow.db \
    WINNOW_DATA=/data

WORKDIR /app

RUN useradd --create-home --uid 10001 winnow \
    && mkdir -p /data \
    && chown -R winnow:winnow /data /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY web/requirements.txt ./web/requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install . \
    && python -m pip install -r web/requirements.txt

COPY web ./web
COPY --from=frontend /build/web/frontend/dist ./web/frontend/dist

USER winnow
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["uvicorn", "winnow.web.main:app", "--host", "0.0.0.0", "--port", "8000"]
