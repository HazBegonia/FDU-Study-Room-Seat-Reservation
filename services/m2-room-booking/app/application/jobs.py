import logging

from app.application.service import process_expired
from app.audit_client import get_audit_client
from app.notification_client import get_notification_client
from app.shared.db import SessionLocal

logger = logging.getLogger(__name__)


def run_once() -> int:
    with SessionLocal() as db:
        count = process_expired(
            db,
            notification=get_notification_client(),
            audit=get_audit_client(),
        )
    if count:
        logger.info("expired applications: %s", count)
    return count


def main() -> None:
    print(f"expired applications: {run_once()}")


if __name__ == "__main__":
    main()
