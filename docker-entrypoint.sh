#!/bin/sh
set -e
cd /app/backend

# A Marketplace customer may not set SECRET_KEY: generate one (sessions reset on restart).
if [ -z "$SECRET_KEY" ]; then
  export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
fi

python manage.py makemigrations tourism --noinput
python manage.py migrate --noinput
python manage.py setup_roles
if [ "${SEED_DEMO:-1}" = "1" ]; then python manage.py seed_demo; fi
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput || true
fi

# ONE worker process: the voice IVR keeps call state in memory. Threads handle concurrency.
exec gunicorn echotrail.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 8 --timeout 90
