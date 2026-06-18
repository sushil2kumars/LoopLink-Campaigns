#!/bin/bash
set -e

echo "Running manage.py check --deploy..."
python manage.py check --deploy 2>/dev/null || true

echo "Waiting for database..."
python manage.py wait_for_db

echo "Running migrations..."
python manage.py migrate --noinput

echo "Collecting static files..."
python manage.py collectstatic --noinput --clear 2>/dev/null || python manage.py collectstatic --noinput

exec "$@"
