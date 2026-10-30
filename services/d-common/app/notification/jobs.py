from app.notification.sender import get_sender
from app.notification.service import process_pending
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        result = process_pending(db, get_sender())
    print(f"notifications processed: {result}")


if __name__ == "__main__":
    main()
