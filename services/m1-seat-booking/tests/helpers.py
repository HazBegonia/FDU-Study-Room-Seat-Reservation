from datetime import UTC, datetime, timedelta


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def future_slot(
    hours: int = 1,
    start_utc_hour: int = 2,
    days: int = 1,
) -> tuple[datetime, datetime]:
    start = (datetime.now(UTC) + timedelta(days=days)).replace(
        hour=start_utc_hour,
        minute=0,
        second=0,
        microsecond=0,
    )
    return start, start + timedelta(hours=hours)
