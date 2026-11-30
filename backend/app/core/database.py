from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import ensure_storage_directories, get_settings, resolve_sqlite_db_path


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def attach_sqlite_pragmas(target_engine: Engine, database_url: str) -> None:
    """Attach SQLite connection pragmas (FKs, busy_timeout, and WAL for file-backed DBs)."""
    if not database_url.startswith("sqlite"):
        return

    is_file_backed = ":memory:" not in database_url

    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=15000")
            if is_file_backed:
                cursor.execute("PRAGMA journal_mode=WAL")
        finally:
            cursor.close()


def ensure_sqlite_wal_mode(target_engine: Engine, database_url: str) -> None:
    """Ensure a file-backed SQLite database is switched to WAL mode outside any transaction."""
    if not database_url.startswith("sqlite") or ":memory:" in database_url:
        return
    with target_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("PRAGMA journal_mode=WAL"))


def create_engine_from_url(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with SQLite foreign-key, timeout, and WAL configuration."""
    db_path = resolve_sqlite_db_path(database_url)
    if db_path is not None:
        db_path.parent.mkdir(parents=True, exist_ok=True)

    connect_args = (
        {"check_same_thread": False, "timeout": 30}
        if database_url.startswith("sqlite")
        else {}
    )
    new_engine = create_engine(database_url, connect_args=connect_args)
    attach_sqlite_pragmas(new_engine, database_url)
    return new_engine


_initial_settings = get_settings()
ensure_storage_directories(_initial_settings)
engine = create_engine_from_url(_initial_settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
