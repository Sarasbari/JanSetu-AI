from collections.abc import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base."""


def normalize_database_url(url: str) -> str:
    """Normalize postgres:// / postgresql:// URIs to postgresql+psycopg:// for SQLAlchemy 2.0."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return cleaned.replace("postgres://", "postgresql+psycopg://", 1)
    if cleaned.startswith("postgresql://"):
        return cleaned.replace("postgresql://", "postgresql+psycopg://", 1)
    return cleaned


db_url = normalize_database_url(settings.database_url)
is_sqlite = db_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=not is_sqlite,
    future=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def ensure_schema_columns(target_engine=engine) -> None:
    """Idempotently add newly introduced columns on existing databases."""
    inspector = inspect(target_engine)
    if "grievances" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("grievances")}
    if "langfuse_trace_status" not in cols:
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE grievances ADD COLUMN langfuse_trace_status VARCHAR(32) DEFAULT 'UNAVAILABLE'"
                )
            )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
