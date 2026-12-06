from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.db.base import Base
from app.main import create_app


def test_task_crud_persists_across_app_restarts(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'tasks.db'}"
    setup_engine = create_engine(database_url)
    Base.metadata.create_all(setup_engine)
    setup_engine.dispose()

    app = create_app(database_url=database_url)
    with TestClient(app) as client:
        assert client.get("/ready").json() == {"status": "ready"}

        created = client.post(
            "/api/v1/tasks",
            json={"title": "Persist me", "description": "Deployment check"},
        )
        assert created.status_code == 201
        task = created.json()

        fetched = client.get(f"/api/v1/tasks/{task['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["title"] == "Persist me"

        updated = client.put(
            f"/api/v1/tasks/{task['id']}",
            json={
                "title": "Updated task",
                "description": None,
                "status": "completed",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "completed"

    restarted_app = create_app(database_url=database_url)
    with TestClient(restarted_app) as client:
        persisted = client.get("/api/v1/tasks")
        assert persisted.status_code == 200
        assert [item["title"] for item in persisted.json()] == ["Updated task"]

        deleted = client.delete(f"/api/v1/tasks/{task['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/v1/tasks/{task['id']}").status_code == 404
