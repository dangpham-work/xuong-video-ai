"""Môi trường Alembic: chạy migration trên `sqlalchemy.url` do `alembic_config` đặt."""

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.xvai.saas.models import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section, {}),
                                     prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Xưởng chỉ chạy migration trực tiếp trên database (online)")
run_migrations_online()
