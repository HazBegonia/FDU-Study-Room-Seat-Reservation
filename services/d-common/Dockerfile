FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /repo

COPY services/d-common /repo/services/d-common
COPY migrations /repo/migrations

RUN pip install --no-cache-dir -e /repo/services/d-common

EXPOSE 8000

CMD ["sh", "-c", "alembic -c services/d-common/alembic.ini upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
