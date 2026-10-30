from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Shanghai")


def now_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def to_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def to_business(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC).astimezone(BUSINESS_TZ)


def is_whole_hour(value: datetime) -> bool:
    return value.minute == 0 and value.second == 0 and value.microsecond == 0


def _valid_on(rule: dict, day: date) -> bool:
    valid_from = rule.get("valid_from")
    valid_to = rule.get("valid_to")
    if valid_from and day < date.fromisoformat(valid_from):
        return False
    if valid_to and day > date.fromisoformat(valid_to):
        return False
    return True


def _window_for(day: date, rule: dict, timezone: ZoneInfo) -> tuple[str, str] | None:
    start = datetime.combine(day, datetime.min.time(), tzinfo=timezone)
    weekday = start.isoweekday()
    for candidate in rule.get("rules", []):
        if int(candidate["weekday"]) == weekday and _valid_on(candidate, day):
            return candidate["open_time"], candidate["close_time"]
    return None


def is_open(rules_doc: dict, start_at: datetime, end_at: datetime) -> bool:
    timezone = ZoneInfo(rules_doc.get("timezone", "Asia/Shanghai"))
    exceptions = {
        item["date"]: item for item in rules_doc.get("exceptions", [])
    }
    cursor = to_business(start_at)
    end_local = to_business(end_at)
    while cursor < end_local:
        day = cursor.date()
        exception = exceptions.get(day.isoformat())
        if exception is not None:
            if exception.get("is_closed"):
                return False
            open_time = exception.get("open_time")
            close_time = exception.get("close_time")
            if not open_time or not close_time:
                return False
        else:
            window = _window_for(day, rules_doc, timezone)
            if window is None:
                return False
            open_time, close_time = window
        if not (open_time <= cursor.strftime("%H:%M") < close_time):
            return False
        cursor += timedelta(hours=1)
    return True
