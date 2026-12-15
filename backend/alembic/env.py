"""Alembic migration environment for the PostgreSQL schema."""
import os
from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy import text

from app.core.config import get_settings
from app.core.models import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
database_url = (os.environ.get("DATABASE_URL") or get_settings().DATABASE_URL or "").strip()
if not database_url:
    raise RuntimeError("DATABASE_URL is required to run Alembic migrations.")
if database_url.startswith("postgresql+psycopg://"):
    config.set_main_option("sqlalchemy.url", database_url)
else:
    config.set_main_option("sqlalchemy.url", database_url.replace("postgresql://", "postgresql+psycopg://", 1))
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata,
                      literal_binds=True, dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.",
                                     poolclass=pool.NullPool)
    with connectable.connect() as connection:
        # Serialize separate deployment/migrate containers targeting this database.
        lock_key = 773492814567
        connection.execute(text("SELECT pg_advisory_lock(:lock_key)"), {"lock_key": lock_key})
        connection.commit()
        try:
            context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(:lock_key)"), {"lock_key": lock_key})
            connection.commit()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
