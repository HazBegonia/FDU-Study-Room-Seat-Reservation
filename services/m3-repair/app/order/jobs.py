from app.notification_client import get_notification_client
from app.order.service import process_escalations
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        count = process_escalations(db, notification=get_notification_client())
    print(f"escalated orders: {count}")


if __name__ == "__main__":
    main()
