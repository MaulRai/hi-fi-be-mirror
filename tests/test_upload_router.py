from fastapi.testclient import TestClient

from main import app


class FakeUploadService:
    def upload(self, file, folder=None):
        return {"url": "https://res.cloudinary/fake.png", "public_id": "fakeid"}


def test_upload_route_success(monkeypatch):
    # configure admin key
    import core.middleware.admin_auth as admin_auth

    admin_auth.ADMIN_API_KEY = "adminkey"

    # replace dependency used by the router
    import v1.routers.upload as upload_router

    monkeypatch.setattr(
        upload_router, "get_upload_service", lambda: FakeUploadService()
    )

    client = TestClient(app)
    files = {"file": ("test.png", b"abc", "image/png")}
    resp = client.post(
        "/media/upload", files=files, headers={"X-Admin-Key": "adminkey"}
    )
    assert resp.status_code == 200
    j = resp.json()
    assert j["url"].startswith("https://res.cloudinary/")
    assert j["public_id"] == "fakeid"


def test_upload_route_unauthorized(monkeypatch):
    import core.middleware.admin_auth as admin_auth

    admin_auth.ADMIN_API_KEY = "adminkey"
    import v1.routers.upload as upload_router

    monkeypatch.setattr(
        upload_router, "get_upload_service", lambda: FakeUploadService()
    )

    client = TestClient(app)
    files = {"file": ("test.png", b"abc", "image/png")}
    resp = client.post("/media/upload", files=files)
    assert resp.status_code in (401, 403)
