FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /repo

COPY services/m2-room-booking /repo/services/m2-room-booking
COPY migrations /repo/migrations

RUN pip install --no-cache-dir -e /repo/services/m2-room-booking

EXPOSE 8002

CMD ["sh", "-c", "alembic -c services/m2-room-booking/alembic.ini upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8002"]
