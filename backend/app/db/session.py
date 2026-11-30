from collections.abc import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base."""


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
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
