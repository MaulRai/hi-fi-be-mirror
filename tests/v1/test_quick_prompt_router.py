from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from core.middleware.admin_auth import verify_admin
from main import app
from v1.routers.chat import get_quick_prompt_service

client = TestClient(app)


def test_get_quick_prompts_success():
    """[+] GET /chat/quick-prompts returns 200."""
    mock_service = MagicMock()
    mock_service.get_prompts.return_value = ["A", "B", "C"]

    app.dependency_overrides[get_quick_prompt_service] = lambda: mock_service

    response = client.get("/chat/quick-prompts")
    assert response.status_code == 200
    assert response.json()["prompts"] == ["A", "B", "C"]

    app.dependency_overrides.clear()


def test_put_quick_prompts_unauthorized():
    """[-] PUT admin/quick-prompts returns 401 without token."""
    # Mock admin api key agar verify_admin tidak lempar 503
    import core.middleware.admin_auth

    original_key = core.middleware.admin_auth.ADMIN_API_KEY
    core.middleware.admin_auth.ADMIN_API_KEY = "dummy_key_for_test"

    # Mock init dependencies
    from core.database.postgres_connection import get_pg_connection
    from v1.routers.chat_admin import get_toggle_service

    app.dependency_overrides[get_pg_connection] = lambda: MagicMock()
    app.dependency_overrides[get_toggle_service] = lambda: MagicMock()

    try:
        response = client.put(
            "/api/v1/chat/admin/quick-prompts",
            json={"prompts": ["New 1", "New 2", "New 3"]},
        )
        # The existing middleware returns 401 Unauthorized for missing API key
        assert response.status_code == 401
    finally:
        core.middleware.admin_auth.ADMIN_API_KEY = original_key
        app.dependency_overrides.clear()


def test_put_quick_prompts_invalid_data():
    """[-] PUT return 422 if empty strings provided (schema validation)."""
    app.dependency_overrides[verify_admin] = lambda: True

    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["", "   ", "valid"]},  # Empty strings
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()


def test_put_quick_prompts_invalid_count():
    """[-] PUT return 422 if not 3 prompts."""
    app.dependency_overrides[verify_admin] = lambda: True

    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["1", "2"]},  # Less than 3
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()


def test_put_quick_prompts_success():
    """[+] PUT returns 200 on valid input and updates DB."""
    from v1.routers.chat_admin import get_quick_prompt_service as admin_get_qps

    app.dependency_overrides[verify_admin] = lambda: True

    mock_service = MagicMock()
    mock_service.update_prompts.return_value = ["A", "B", "C"]

    app.dependency_overrides[admin_get_qps] = lambda: mock_service

    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["A", "B", "C"]},
    )
    assert response.status_code == 200
    assert response.json()["prompts"] == ["A", "B", "C"]
    mock_service.update_prompts.assert_called_once_with(["A", "B", "C"])
    app.dependency_overrides.clear()


def test_service_singletons_initialization():
    """Test the singletons getter actually creates instance if None."""
    # Reset globals in both routers just in case
    import os
    from unittest.mock import patch

    import v1.routers.chat as public_router
    import v1.routers.chat_admin as admin_router

    with patch.dict(
        os.environ, {"CONNSTRING": "postgresql://dummy:dummy@localhost:5432/dummy"}
    ):
        with patch(
            "core.database.postgres_connection.PostgresConnection.__init__",
            return_value=None,
        ):
            public_router._quick_prompt_service = None
            svc1 = public_router.get_quick_prompt_service()
            assert svc1 is not None

            admin_router._quick_prompt_service = None
            svc2 = admin_router.get_quick_prompt_service()
            assert svc2 is not None
