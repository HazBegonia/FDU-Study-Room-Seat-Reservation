from datetime import UTC, date, datetime, time, timedelta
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


def _window_for_day(
    day: date,
    rules_doc: dict,
    timezone: ZoneInfo,
    exceptions: dict[str, dict],
) -> tuple[str, str] | None:
    exception = exceptions.get(day.isoformat())
    if exception is not None:
        if exception.get("is_closed"):
            return None
        open_time = exception.get("open_time")
        close_time = exception.get("close_time")
        if not open_time or not close_time:
            return None
        return open_time, close_time
    return _window_for(day, rules_doc, timezone)


def is_open(rules_doc: dict, start_at: datetime, end_at: datetime) -> bool:
    timezone = ZoneInfo(rules_doc.get("timezone", "Asia/Shanghai"))
    exceptions = {
        item["date"]: item for item in rules_doc.get("exceptions", [])
    }
    cursor = to_business(start_at)
    end_local = to_business(end_at)
    while cursor < end_local:
        window = _window_for_day(cursor.date(), rules_doc, timezone, exceptions)
        if window is None:
            return False
        open_time, close_time = window
        if not (open_time <= cursor.strftime("%H:%M") < close_time):
            return False
        cursor += timedelta(hours=1)
    return True


def open_minutes_between(rules_doc: dict, start_at: datetime, end_at: datetime) -> int:
    timezone = ZoneInfo(rules_doc.get("timezone", "Asia/Shanghai"))
    exceptions = {
        item["date"]: item for item in rules_doc.get("exceptions", [])
    }
    start_local = to_business(start_at)
    end_local = to_business(end_at)
    if end_local <= start_local:
        return 0

    total = 0.0
    day = start_local.date()
    while day <= end_local.date():
        window = _window_for_day(day, rules_doc, timezone, exceptions)
        if window is not None:
            open_time, close_time = window
            open_at = datetime.combine(day, time.fromisoformat(open_time), tzinfo=timezone)
            close_at = datetime.combine(day, time.fromisoformat(close_time), tzinfo=timezone)
            overlap_start = max(open_at, start_local)
            overlap_end = min(close_at, end_local)
            if overlap_end > overlap_start:
                total += (overlap_end - overlap_start).total_seconds() / 60
        day += timedelta(days=1)
    return int(round(total))
