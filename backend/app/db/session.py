from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    hide_parameters=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)

WorkspaceSessionLocal = (
    sessionmaker(
        bind=create_engine(settings.workspace_database_url, pool_pre_ping=True, hide_parameters=True),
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
