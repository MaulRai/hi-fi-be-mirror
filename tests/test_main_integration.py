from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_admin_router_is_registered():
    """Memastikan router admin terdaftar di aplikasi utama."""
    # Kita cek salah satu endpoint admin.
    # Jika terdaftar, minimal akan kena auth check (401 atau 503 tergantung env).
    # Jika TIDAK terdaftar, akan return 404.
    response = client.get("/api/v1/chat/admin/status")

    assert response.status_code != 404, "Router admin harusnya terdaftar di main.py"
