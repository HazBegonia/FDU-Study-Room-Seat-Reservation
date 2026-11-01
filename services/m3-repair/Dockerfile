FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /repo

COPY services/m3-repair /repo/services/m3-repair
COPY migrations /repo/migrations

RUN pip install --no-cache-dir -e /repo/services/m3-repair

EXPOSE 8003

CMD ["sh", "-c", "alembic -c services/m3-repair/alembic.ini upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8003"]
