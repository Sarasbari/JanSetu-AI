from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "jansetu-ai-backend"}
    assert float(res.headers["x-process-time-ms"]) >= 0.0
