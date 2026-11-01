from uuid import uuid4

from app.audit_client import AuditClient
from app.notification_client import NotificationClient
from app.shared.errors import ApiError
from app.shared.time import now_utc


def notify(
    client: NotificationClient | None,
    *,
    event_id: str,
    recipient_id: int,
    notification_type: str,
    application_id: int,
    title: str,
    body: str,
) -> None:
    if client is None:
        return
    try:
        client.send(
            {
                "event_id": event_id,
                "source": "m2",
                "recipient_id": recipient_id,
                "type": notification_type,
                "object_type": "room_application",
                "object_id": str(application_id),
                "content": {"title": title, "body": body},
            }
        )
    except ApiError:
        return


def audit(
    client: AuditClient | None,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    application_id: int,
    summary: dict | None = None,
) -> None:
    if client is None:
        return
    try:
        client.send(
            {
                "event_id": uuid4().hex,
                "source": "m2",
                "actor_type": actor_type,
                "actor_id": actor_id,
                "action": action,
                "object_type": "room_application",
                "object_id": str(application_id),
                "result": "SUCCESS",
                "change_summary": summary or {},
                "request_id": "",
                "occurred_at": now_utc().isoformat() + "Z",
            }
        )
    except ApiError:
        return
