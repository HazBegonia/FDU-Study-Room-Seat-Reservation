from datetime import UTC, datetime, timedelta


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def future_slot(hours: int = 2, start_utc_hour: int = 2, days: int = 1):
    start = (datetime.now(UTC) + timedelta(days=days)).replace(
        hour=start_utc_hour, minute=0, second=0, microsecond=0
    )
    return start, start + timedelta(hours=hours)


def application_payload(space_id: int = 1, **kwargs):
    start, end = future_slot()
    return {
        "space_id": space_id,
        "start_at": start.isoformat(),
        "end_at": end.isoformat(),
        "purpose": "小组讨论",
        "expected_people": 20,
        **kwargs,
    }
