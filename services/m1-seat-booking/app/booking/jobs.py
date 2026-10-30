from app.booking.service import process_no_shows
from app.shared.db import SessionLocal


def main() -> None:
    with SessionLocal() as db:
        count = process_no_shows(db)
    print(f"no-show bookings processed: {count}")


if __name__ == "__main__":
    main()
