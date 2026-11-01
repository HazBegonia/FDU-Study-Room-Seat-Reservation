from app.d_client import get_d_client
from app.notification_client import get_notification_client
from app.order.service import process_escalations
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        count = process_escalations(
            db,
            notification=get_notification_client(),
            d_client=get_d_client(),
        )
    print(f"escalated orders: {count}")


if __name__ == "__main__":
    main()
