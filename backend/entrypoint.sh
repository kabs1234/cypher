#!/bin/sh
set -e

echo "==> Applying database migrations..."
python manage.py migrate --noinput

echo "==> Loading seed data (skipped if the database already has data)..."
python manage.py seed

echo "==> Collecting static files..."
python manage.py collectstatic --noinput

echo "==> Starting gunicorn on 0.0.0.0:8000..."
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 60
