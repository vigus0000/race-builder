from fastapi.testclient import TestClient


def test_health_returns_ok(tmp_path):
    from app.main import create_app

    with TestClient(create_app(db_path=tmp_path / "test.db")) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
