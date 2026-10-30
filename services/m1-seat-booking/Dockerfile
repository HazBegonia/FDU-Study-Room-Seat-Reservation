FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /repo

COPY services/m1-seat-booking /repo/services/m1-seat-booking
COPY migrations /repo/migrations

RUN pip install --no-cache-dir -e /repo/services/m1-seat-booking

EXPOSE 8001

CMD ["sh", "-c", "alembic -c services/m1-seat-booking/alembic.ini upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8001"]
