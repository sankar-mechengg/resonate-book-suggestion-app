# Backend image for Railway. Railway finds this file because the service's
# root directory is "/". The frontend is deployed separately, on Vercel.
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 ENVIRONMENT=production
WORKDIR /srv/backend

COPY backend/requirements.txt .
RUN pip install --disable-pip-version-check -r requirements.txt

COPY database /srv/database
COPY backend/app ./app

# One worker on purpose: SQLite and the background jobs live in one process.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-server-header"]
