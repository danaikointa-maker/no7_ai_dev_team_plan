FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/apps/api
WORKDIR /app

COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY apps/api ./apps/api
COPY config ./config
COPY alembic.ini ./alembic.ini
COPY infra/migrations ./infra/migrations
COPY scripts/provision_user.py ./scripts/provision_user.py
COPY scripts/smoke_check.py ./scripts/smoke_check.py

EXPOSE 8000
USER 10001:10001
CMD ["uvicorn", "no7_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
