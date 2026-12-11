from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


runtime_pool = dict(pool_size=4, max_overflow=2, pool_timeout=3, connect_args={"connect_timeout": 3})
if settings.app_env != "production":
    runtime_pool = {}

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    hide_parameters=True,
    **runtime_pool,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)

WorkspaceSessionLocal = (
    sessionmaker(
        bind=create_engine(settings.workspace_database_url, pool_pre_ping=True, hide_parameters=True, **runtime_pool),
        autoflush=False,
    )
    if settings.workspace_database_url else SessionLocal
)


def check_runtime_login(bind, expected):
    @event.listens_for(bind, "connect")
    def validate(connection, _record):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT session_user, current_user, rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb
                FROM pg_catalog.pg_roles WHERE rolname = session_user
            """)
            login, active, elevated = cursor.fetchone()
        connection.rollback()
        if login != expected or active != expected or elevated:
            raise RuntimeError("PostgreSQL runtime login does not meet privilege requirements.")


if settings.app_env == "production":
    check_runtime_login(engine, "razorrecon_account")
    check_runtime_login(WorkspaceSessionLocal.kw["bind"], "razorrecon_finance")
