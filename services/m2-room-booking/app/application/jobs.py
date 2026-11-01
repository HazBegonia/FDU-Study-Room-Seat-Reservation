from app.application.service import process_expired
from app.audit_client import get_audit_client
from app.notification_client import get_notification_client
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        count = process_expired(
            db,
            notification=get_notification_client(),
            audit=get_audit_client(),
        )
    print(f"expired applications: {count}")


if __name__ == "__main__":
    main()
