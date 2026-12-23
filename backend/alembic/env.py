from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings, normalize_database_url
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_database_url(*, offline: bool) -> str:
    settings = get_settings()
    if settings.is_database_configured:
        return normalize_database_url(settings.database_url)
    if offline:
        # Dialect-only URL for offline SQL generation when .env is not configured yet
        return "postgresql+psycopg://"
    raise RuntimeError(
        "DATABASE_URL is not configured. Set DATABASE_URL in backend/.env before running online migrations."
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emits PostgreSQL DDL without a live DB connection)."""
    url = _get_database_url(offline=True)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against configured PostgreSQL."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _get_database_url(offline=False)

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
