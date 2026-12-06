from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from uuid import UUID

from app.auth import get_current_user_id
from app.db.base import Base
from app.main import create_app

USER_ONE = UUID("f0c2e826-cce9-4d18-9811-af5d22d80d59")
USER_TWO = UUID("a4572a9d-b982-4cb0-a86a-59201020aa3f")


def create_test_app(database_url: str, user_id: UUID):
    app = create_app(database_url=database_url)
    app.dependency_overrides[get_current_user_id] = lambda: user_id
    return app


def create_test_database(database_url: str) -> None:
    setup_engine = create_engine(database_url)
    Base.metadata.create_all(setup_engine)
    setup_engine.dispose()


def test_task_crud_persists_across_app_restarts(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'tasks.db'}"
    create_test_database(database_url)

    app = create_test_app(database_url, USER_ONE)
    with TestClient(app) as client:
        assert client.get("/ready").json() == {"status": "ready"}

        created = client.post(
            "/api/v1/tasks",
            json={
                "title": "Persist me",
                "description": "Deployment check",
                "user_id": str(USER_TWO),
            },
        )
        assert created.status_code == 201
        task = created.json()
        assert task["user_id"] == str(USER_ONE)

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

    restarted_app = create_test_app(database_url, USER_ONE)
    with TestClient(restarted_app) as client:
        persisted = client.get("/api/v1/tasks")
        assert persisted.status_code == 200
        assert [item["title"] for item in persisted.json()] == ["Updated task"]

        deleted = client.delete(f"/api/v1/tasks/{task['id']}")
        assert deleted.status_code == 204
        assert client.get(f"/api/v1/tasks/{task['id']}").status_code == 404


def test_users_cannot_access_each_others_tasks(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'ownership.db'}"
    create_test_database(database_url)

    owner_app = create_test_app(database_url, USER_ONE)
    with TestClient(owner_app) as owner_client:
        created = owner_client.post(
            "/api/v1/tasks",
            json={"title": "Private task"},
        )
        assert created.status_code == 201
        task_id = created.json()["id"]

    other_user_app = create_test_app(database_url, USER_TWO)
    with TestClient(other_user_app) as other_user_client:
        assert other_user_client.get(f"/api/v1/tasks/{task_id}").status_code == 404
        assert other_user_client.get("/api/v1/tasks").json() == []
        assert (
            other_user_client.put(
                f"/api/v1/tasks/{task_id}",
                json={
                    "title": "Unauthorized update",
                    "description": None,
                    "status": "completed",
                },
            ).status_code
            == 404
        )
        assert other_user_client.delete(f"/api/v1/tasks/{task_id}").status_code == 404

    owner_app = create_test_app(database_url, USER_ONE)
    with TestClient(owner_app) as owner_client:
        assert owner_client.get(f"/api/v1/tasks/{task_id}").status_code == 200
        assert owner_client.delete(f"/api/v1/tasks/{task_id}").status_code == 204


def test_task_routes_fail_closed_without_supabase_configuration(
    tmp_path,
    monkeypatch,
):
    database_url = f"sqlite:///{tmp_path / 'auth-config.db'}"
    create_test_database(database_url)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    app = create_app(database_url=database_url)

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/tasks",
            headers={"Authorization": "Bearer test-token"},
        )

    assert response.status_code == 503


def test_task_routes_reject_missing_bearer_token(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'missing-token.db'}"
    create_test_database(database_url)
    app = create_app(database_url=database_url)

    with TestClient(app) as client:
        response = client.get("/api/v1/tasks")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
