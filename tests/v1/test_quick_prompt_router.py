from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from main import app
from v1.routers.chat import get_quick_prompt_service
from v1.routers.chat_admin import get_quick_prompt_service as get_admin_quick_prompt_service
from core.middleware.admin_auth import verify_admin

client = TestClient(app)

def test_get_quick_prompts_success():
    """[+] GET /chat/quick-prompts returns 200."""
    mock_service = MagicMock()
    mock_service.get_prompts.return_value = ["A", "B", "C"]
    
    app.dependency_overrides[get_quick_prompt_service] = lambda: mock_service
    
    response = client.get("/api/v1/chat/quick-prompts")
    assert response.status_code == 200
    assert response.json()["prompts"] == ["A", "B", "C"]
    
    app.dependency_overrides.clear()

def test_put_quick_prompts_unauthorized():
    """[-] PUT admin/quick-prompts returns 401 without token."""
    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["New 1", "New 2", "New 3"]}
    )
    # The existing middleware returns 401 Unauthorized for missing API key
    assert response.status_code == 401

def test_put_quick_prompts_invalid_data():
    """[-] PUT return 422 if empty strings provided (schema validation)."""
    app.dependency_overrides[verify_admin] = lambda: True
    
    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["", "   ", "valid"]} # Empty strings
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()

def test_put_quick_prompts_invalid_count():
    """[-] PUT return 422 if not 3 prompts."""
    app.dependency_overrides[verify_admin] = lambda: True
    
    response = client.put(
        "/api/v1/chat/admin/quick-prompts",
        json={"prompts": ["1", "2"]} # Less than 3
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()
