import logging

from app.d_client import get_d_client
from app.notification_client import get_notification_client
from app.order.service import process_escalations
from app.shared.db import SessionLocal

logger = logging.getLogger(__name__)


def run_once() -> int:
    with SessionLocal() as db:
        count = process_escalations(
            db,
            notification=get_notification_client(),
            d_client=get_d_client(),
        )
    if count:
        logger.info("escalated orders: %s", count)
    return count


def main() -> None:
    print(f"escalated orders: {run_once()}")


if __name__ == "__main__":
    main()
