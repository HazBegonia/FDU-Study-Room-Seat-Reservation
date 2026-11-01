def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def order_payload(space_id: int = 1, **kwargs):
    return {
        "space_id": space_id,
        "seat_id": 1,
        "description": "插座无法通电",
        "priority": "NORMAL",
        **kwargs,
    }
