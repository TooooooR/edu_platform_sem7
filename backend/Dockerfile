# Django REST API: gunicorn + WhiteNoise (static files of Django Admin)
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# static files are collected at build time (no database and no real secrets needed)
RUN DJANGO_SECRET_KEY=build-only DB_ENGINE=sqlite python manage.py collectstatic --noinput

EXPOSE 8000

# migrate -> seed demo data (once) -> gunicorn
CMD ["python", "docker_entrypoint.py"]
