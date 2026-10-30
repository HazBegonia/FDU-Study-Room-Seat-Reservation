from app.application.service import process_expired
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        count = process_expired(db)
    print(f"expired applications: {count}")


if __name__ == "__main__":
    main()
