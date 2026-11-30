#!/usr/bin/env bash
set -o errexit
python manage.py migrate --noinput
python manage.py seed_content
python manage.py ensure_superuser
exec gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --log-file -
