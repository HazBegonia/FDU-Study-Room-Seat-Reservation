from sqlalchemy import func, select

from app.catalog.models import Seat, Space
from app.identity.models import Permission, Role, RolePermission, User, UserRole
from app.seed import seed


def _counts(db) -> dict[str, int]:
    models = [User, Role, Permission, RolePermission, UserRole, Space, Seat]
    return {
        model.__tablename__: db.scalar(select(func.count()).select_from(model)) or 0
        for model in models
    }


def test_seed_is_idempotent(db):
    before = _counts(db)

    seed(db)

    assert _counts(db) == before


def test_seeded_room_admin_has_global_scope(db):
    user = db.scalar(select(User).where(User.username == "roomadmin1"))
    assert user is not None
    link = db.scalar(select(UserRole).where(UserRole.user_id == user.id))

    assert link is not None
    assert link.scope_type == "global"
    assert link.scope_id is None
