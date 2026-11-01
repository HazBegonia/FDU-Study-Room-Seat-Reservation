from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.shared.config import get_settings
from app.shared.db import Base

config = context.config
service = config.get_main_option("service", "d")

if service == "d":
    from app.audit import models as audit_models  # noqa: F401
    from app.catalog import models as catalog_models  # noqa: F401
    from app.identity import models as identity_models  # noqa: F401
    from app.notification import models as notification_models  # noqa: F401
elif service == "m1":
    from app.booking import models as booking_models  # noqa: F401
elif service == "m2":
    from app.application import models as application_models  # noqa: F401
elif service == "m3":
    from app.order import models as order_models  # noqa: F401
else:
    raise RuntimeError(f"unknown service for migrations: {service}")

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", get_settings().database_url)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
