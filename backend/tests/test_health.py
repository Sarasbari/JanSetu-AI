from fastapi.testclient import TestClient

from app.db.session import normalize_database_url
from app.main import app


def test_health_check() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "jansetu-ai-backend"}
    assert float(res.headers["x-process-time-ms"]) >= 0.0


def test_normalize_database_url_postgres_scheme() -> None:
    assert (
        normalize_database_url("postgres://user:pass@host:5432/postgres?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/postgres?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/postgres?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/postgres?sslmode=require"
    )
    assert normalize_database_url("sqlite:///./jansetu.db") == "sqlite:///./jansetu.db"
