# ─── Stage 1: Webpack build ────────────────────────────────────────────────
FROM node:22-bookworm AS webpack-builder

WORKDIR /build

COPY package.json package-lock.json ./
RUN npm ci

COPY webpack/ webpack/
COPY styles/ styles/
COPY looplink/ looplink/

RUN npm run build


# ─── Stage 2: Django application ───────────────────────────────────────────
FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    django~=6.0 \
    djangorestframework \
    django-environ \
    django-htmx \
    django-redis \
    django-redis-sessions \
    django-bulk-update \
    django-components \
    psycopg[binary] \
    redis \
    gunicorn \
    qrcode[pil] \
    jinja2 \
    requests \
    invoke \
    termcolor \
    ipython

COPY . .

COPY --from=webpack-builder /build/bundled_assets/ /app/bundled_assets/

RUN chmod +x /app/entrypoint.sh && \
    mkdir -p /app/staticfiles /app/media

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]

CMD ["gunicorn", "looplink.project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--reload"]
