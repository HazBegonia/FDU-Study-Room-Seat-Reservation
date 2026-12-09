from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.catalog.models import Seat, Space, SpaceOpenRule
from app.identity.models import (
    Department,
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
    UserSession,
)
from app.shared.config import get_settings
from app.shared.db import SessionLocal
from app.shared.security import hash_password

PERMISSIONS: list[tuple[str, str, str]] = [
    ("m1.booking.create", "创建预约", "M1"),
    ("m1.booking.read_self", "查看本人预约", "M1"),
    ("m1.booking.read_all", "查看全部预约", "M1"),
    ("m1.seat.manage", "管理座位状态", "M1"),
    ("m1.checkin.scan", "生成或查看签到码", "M1"),
    ("m1.stats.read", "查看预约统计", "M1"),
    ("m2.application.create", "提交教室申请", "M2"),
    ("m2.application.read_self", "查看本人申请", "M2"),
    ("m2.application.approve", "审批教室申请", "M2"),
    ("m2.application.read_all", "查看全部申请", "M2"),
    ("m3.order.create", "报修", "M3"),
    ("m3.order.read_self", "查看本人工单", "M3"),
    ("m3.order.read_all", "查看全部工单", "M3"),
    ("m3.order.assign", "派单", "M3"),
    ("m3.order.process", "接单与维修", "M3"),
    ("m3.order.accept_self", "验收本人上报的工单", "M3"),
    ("m3.order.accept_all", "验收全部工单", "M3"),
    ("m3.order.rate", "评价", "M3"),
    ("d.user.manage", "用户管理", "D"),
    ("d.role.manage", "角色与授权", "D"),
    ("d.catalog.manage", "空间与座位主数据", "D"),
    ("d.audit.read", "查询审计", "D"),
    ("d.notification.read", "查询通知", "D"),
]

STUDENT_PERMISSIONS = {
    "m1.booking.create",
    "m1.booking.read_self",
    "m2.application.create",
    "m2.application.read_self",
    "m3.order.create",
    "m3.order.read_self",
    "m3.order.accept_self",
    "m3.order.rate",
}

ROOM_ADMIN_PERMISSIONS = STUDENT_PERMISSIONS | {
    "m1.booking.read_all",
    "m1.seat.manage",
    "m1.checkin.scan",
    "m1.stats.read",
    "m2.application.approve",
    "m2.application.read_all",
    "d.catalog.manage",
}

OPERATIONS_PERMISSIONS = {
    "m1.booking.read_all",
    "m1.stats.read",
    "m2.application.read_all",
    "m3.order.read_all",
}

REPAIR_PERMISSIONS = STUDENT_PERMISSIONS | {
    "m3.order.read_all",
    "m3.order.process",
}

ROLE_PERMISSIONS = {
    "student": STUDENT_PERMISSIONS,
    "room_admin": ROOM_ADMIN_PERMISSIONS,
    "operations_admin": OPERATIONS_PERMISSIONS,
    "repair_staff": REPAIR_PERMISSIONS,
    "super_admin": {code for code, _, _ in PERMISSIONS},
}

# 复旦大学院系专业（来源：https://www.fudan.edu.cn/489/list.htm），顺序与官网一致。
DEPARTMENTS: list[tuple[str, str]] = [
    ("CHINESE", "中国语言文学系"),
    ("DFLL", "外国语言文学学院"),
    ("HISTORY", "历史学系"),
    ("TOURISM", "旅游学系"),
    ("CHM", "文物与博物馆学系"),
    ("PHILOSOPHY", "哲学学院"),
    ("LAW", "法学院"),
    ("SIRPA", "国际关系与公共事务学院"),
    ("SSDPP", "社会发展与公共政策学院"),
    ("JOURNALISM", "新闻学院"),
    ("ECON", "经济学院"),
    ("FISF", "国际金融学院"),
    ("FDSM", "管理学院"),
    ("SOM", "马克思主义学院"),
    ("ICES", "国际文化交流学院"),
    ("MATH", "数学科学学院"),
    ("PHYS", "物理学系"),
    ("IMP", "现代物理研究所/核科学与技术系"),
    ("CHEM", "化学系"),
    ("POLYMER", "高分子科学系"),
    ("ENV", "环境科学与工程系"),
    ("AOS", "大气与海洋科学系"),
    ("SME", "微电子学院"),
    ("AERO", "航空航天系"),
    ("LIFE", "生命科学学院"),
    ("SDS", "大数据学院"),
    ("ICMNE", "集成电路与微纳电子创新学院"),
    ("AI", "计算与智能创新学院"),
    ("BME", "生物医学工程与技术创新学院"),
    ("CIRAM", "智能机器人与先进制造创新学院"),
    ("ICOME", "智能材料与未来能源创新学院"),
    ("FIT", "未来信息创新学院"),
    ("BASICMED", "基础医学院"),
    ("ZHONGSHAN", "中山临床医学院"),
    ("HUASHAN", "华山临床医学院"),
    ("SPH", "公共卫生学院"),
    ("SPFDU", "药学院"),
    ("NURSING", "护理学院"),
    ("STOMATOLOGY", "口腔医学院"),
    ("SFMS", "法医学与法庭科学学院"),
    ("ENGINEER", "卓越工程师学院"),
    ("GLOBALCOMM", "国际传播与全球领导力学院"),
    ("BIOTECH", "生物技术学院"),
    ("GLOBALSOUTH", "上海全球南方学院"),
    ("ART", "艺术教育中心"),
    ("PE", "体育教学部"),
    ("CCE", "终身教育集团(终身教育学院)"),
]


def seed(db: Session) -> None:
    _remove_legacy_manager_role(db)
    permissions = {
        code: _get_or_create_permission(db, code, name, module)
        for code, name, module in PERMISSIONS
    }
    db.flush()

    roles = {
        code: _get_or_create_role(db, code, _role_name(code))
        for code in ROLE_PERMISSIONS
    }
    db.flush()

    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        _ensure_role_permissions(db, roles[role_code], {permissions[c] for c in permission_codes})

    seeded_departments = {
        code: _get_or_create_department(db, code, name)
        for code, name in DEPARTMENTS
    }
    department = seeded_departments["AI"]
    db.flush()

    users = [
        ("admin", "系统管理员", department, "super_admin"),
        ("roomadmin1", "教室管理员", department, "room_admin"),
        ("ops1", "运营管理员", department, "operations_admin"),
        ("student1", "测试学生", department, "student"),
        ("repair1", "维修人员", department, "repair_staff"),
    ]
    user_map: dict[str, User] = {}
    for username, display_name, dept, role_code in users:
        user = _get_or_create_user(db, username, display_name, dept)
        user_map[username] = user
        _ensure_user_role(db, user, roles[role_code])

    lib = _get_or_create_space(
        db, "LIB-3F-01", "图书馆三楼自习室", None, "public"
    )
    cs = _get_or_create_space(
        db, "CS-101", "计算机学院 101", department, "department"
    )
    db.flush()

    for code, socket_types in [
        ("A-01", ["fixed"]),
        ("A-02", ["fixed", "rail"]),
        ("A-03", ["rail"]),
        ("A-04", ["fixed"]),
        ("A-05", []),
    ]:
        _get_or_create_seat(db, lib, code, socket_types)
    for code, socket_types in [
        ("B-01", ["fixed"]),
        ("B-02", ["rail"]),
        ("B-03", []),
    ]:
        _get_or_create_seat(db, cs, code, socket_types)

    for space in (lib, cs):
        _ensure_open_rules(db, space)

    room_admin_link = db.scalar(
        select(UserRole).where(
            UserRole.user_id == user_map["roomadmin1"].id,
            UserRole.role_id == roles["room_admin"].id,
        )
    )
    if room_admin_link is not None:
        # 本期教室管理员管理全部空间，不按院系或空间拆分。
        room_admin_link.scope_type = "global"
        room_admin_link.scope_id = None

    db.commit()


def _remove_legacy_manager_role(db: Session) -> None:
    """删除早期演示数据中的 manager 角色和 manager1 账号。

    当前统一使用 room_admin（教室管理员），不再保留“自习室管理员”角色。
    """
    legacy_role = db.scalar(select(Role).where(Role.code == "manager"))
    legacy_user = db.scalar(select(User).where(User.username == "manager1"))
    if legacy_user is not None:
        db.execute(delete(UserSession).where(UserSession.user_id == legacy_user.id))
        db.execute(delete(UserRole).where(UserRole.user_id == legacy_user.id))
        db.execute(delete(User).where(User.id == legacy_user.id))
    if legacy_role is not None:
        db.execute(delete(UserRole).where(UserRole.role_id == legacy_role.id))
        db.execute(
            delete(RolePermission).where(RolePermission.role_id == legacy_role.id)
        )
        db.execute(delete(Role).where(Role.id == legacy_role.id))


def _role_name(code: str) -> str:
    return {
        "student": "普通学生",
        "room_admin": "教室管理员",
        "operations_admin": "运营管理员",
        "repair_staff": "物业报修人员",
        "super_admin": "超级系统管理员",
    }[code]


def _get_or_create_permission(db: Session, code: str, name: str, module: str) -> Permission:
    permission = db.scalar(select(Permission).where(Permission.code == code))
    if permission is None:
        permission = Permission(code=code, name=name, module=module)
        db.add(permission)
    return permission


def _get_or_create_role(db: Session, code: str, name: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:
        role = Role(code=code, name=name)
        db.add(role)
    return role


def _ensure_role_permissions(db: Session, role: Role, permissions: set[Permission]) -> None:
    current_codes = set(
        db.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
        ).all()
    )
    for permission in permissions:
        if permission.code not in current_codes:
            db.add(RolePermission(role_id=role.id, permission_id=permission.id))


def _get_or_create_department(db: Session, code: str, name: str) -> Department:
    department = db.scalar(select(Department).where(Department.code == code))
    if department is None:
        department = Department(code=code, name=name)
        db.add(department)
    return department


def _get_or_create_user(
    db: Session,
    username: str,
    display_name: str,
    department: Department,
) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(
            username=username,
            password_hash=hash_password(get_settings().seed_admin_password),
            display_name=display_name,
            department_id=department.id,
            status="ENABLED",
        )
        db.add(user)
    return user


def _ensure_user_role(db: Session, user: User, role: Role) -> None:
    if user.id is None:
        db.flush()
    exists = db.scalar(
        select(UserRole.id).where(UserRole.user_id == user.id, UserRole.role_id == role.id)
    )
    if exists is None:
        db.add(UserRole(user_id=user.id, role_id=role.id, scope_type="global"))


def _get_or_create_space(
    db: Session,
    code: str,
    name: str,
    department: Department | None,
    category: str,
) -> Space:
    space = db.scalar(select(Space).where(Space.code == code))
    if space is None:
        space = Space(
            code=code,
            name=name,
            department_id=department.id if department else None,
            category=category,
        )
        db.add(space)
        db.flush()
    return space


def _get_or_create_seat(
    db: Session,
    space: Space,
    code: str,
    socket_types: list[str],
) -> Seat:
    seat = db.scalar(select(Seat).where(Seat.space_id == space.id, Seat.code == code))
    if seat is None:
        seat = Seat(space_id=space.id, code=code, socket_types=socket_types)
        db.add(seat)
    return seat


def _ensure_open_rules(db: Session, space: Space) -> None:
    exists = db.scalar(select(SpaceOpenRule.id).where(SpaceOpenRule.space_id == space.id))
    if exists is not None:
        return
    for weekday in range(1, 6):
        db.add(
            SpaceOpenRule(
                space_id=space.id,
                weekday=weekday,
                open_time="08:00",
                close_time="22:00",
            )
        )
    for weekday in (6, 7):
        db.add(
            SpaceOpenRule(
                space_id=space.id,
                weekday=weekday,
                open_time="09:00",
                close_time="21:00",
            )
        )


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("seed complete")


if __name__ == "__main__":
    main()
