import logging

from app.notification.sender import get_sender
from app.notification.service import process_pending
from app.shared.db import SessionLocal

logger = logging.getLogger(__name__)


def run_once() -> dict[str, int]:
    with SessionLocal() as db:
        result = process_pending(db, get_sender())
    if any(result.values()):
        logger.info("notifications processed: %s", result)
    return result


def main() -> None:
    print(f"notifications processed: {run_once()}")


if __name__ == "__main__":
    main()
