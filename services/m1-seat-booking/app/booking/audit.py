from uuid import uuid4

from app.audit_client import AuditClient
from app.shared.deps import UserContext
from app.shared.errors import ApiError
from app.shared.time import now_utc


def emit(
    client: AuditClient,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    object_type: str,
    object_id: str,
    request_id: str = "",
    change_summary: dict | None = None,
) -> bool:
    try:
        client.send(
            {
                "event_id": uuid4().hex,
                "source": "m1",
                "actor_type": actor_type,
                "actor_id": actor_id,
                "action": action,
                "object_type": object_type,
                "object_id": object_id,
                "result": "SUCCESS",
                "change_summary": change_summary or {},
                "request_id": request_id,
                "occurred_at": now_utc().isoformat() + "Z",
            }
        )
    except ApiError:
        return False
    return True


def emit_for_user(
    client: AuditClient,
    user: UserContext,
    *,
    action: str,
    object_type: str,
    object_id: str,
    request_id: str = "",
    change_summary: dict | None = None,
) -> bool:
    return emit(
        client,
        actor_type="USER",
        actor_id=str(user.user_id),
        action=action,
        object_type=object_type,
        object_id=object_id,
        request_id=request_id,
        change_summary=change_summary,
    )
