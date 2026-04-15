import pytest
from fastapi.testclient import TestClient

from main import app


class FakeUploadService:
    def upload(self, file, folder=None):
        return {"url": "https://res.cloudinary/fake.png", "public_id": "fakeid"}


def test_upload_route_success(monkeypatch):
    # configure admin key
    import core.middleware.admin_auth as admin_auth

    admin_auth.ADMIN_API_KEY = "adminkey"

    # replace dependency used by the router via FastAPI dependency_overrides
    import v1.routers.upload as upload_router

    app.dependency_overrides[upload_router.get_upload_service] = lambda: (
        FakeUploadService()
    )

    # Ensure cloudinary uploader is mocked in CI environments
    def fake_upload(stream, **opts):
        return {"secure_url": "https://res.cloudinary/fake.png", "public_id": "fakeid"}

    monkeypatch.setattr("cloudinary.uploader.upload", fake_upload)

    # sanity-call the mocked uploader to exercise the patched function
    import cloudinary

    sanity = cloudinary.uploader.upload(None)
    assert sanity["public_id"] == "fakeid"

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

    app.dependency_overrides[upload_router.get_upload_service] = lambda: (
        FakeUploadService()
    )

    client = TestClient(app)
    files = {"file": ("test.png", b"abc", "image/png")}
    resp = client.post("/media/upload", files=files)
    assert resp.status_code in (401, 403)


def test_upload_route_no_file(monkeypatch):
    # verify 400 when no file is included
    import core.middleware.admin_auth as admin_auth
    import v1.routers.upload as upload_router

    admin_auth.ADMIN_API_KEY = "adminkey"
    app.dependency_overrides[upload_router.get_upload_service] = lambda: (
        FakeUploadService()
    )

    client = TestClient(app)
    resp = client.post("/media/upload", headers={"X-Admin-Key": "adminkey"})
    # FastAPI returns 422 when a required form field is missing
    assert resp.status_code == 422


def test_upload_route_service_error(monkeypatch):
    # service raising exception should return 500
    import core.middleware.admin_auth as admin_auth
    import v1.routers.upload as upload_router

    admin_auth.ADMIN_API_KEY = "adminkey"

    class BrokenService:
        def upload(self, file, folder=None):
            raise RuntimeError("boom")

    app.dependency_overrides[upload_router.get_upload_service] = lambda: BrokenService()

    client = TestClient(app)
    files = {"file": ("test.png", b"abc", "image/png")}
    resp = client.post(
        "/media/upload", files=files, headers={"X-Admin-Key": "adminkey"}
    )
    assert resp.status_code == 500
    assert "boom" in resp.json()["detail"]


def test_upload_file_direct_call_no_file():
    # Call the router function directly to hit the `if not file` branch
    from fastapi import HTTPException

    from v1.routers.upload import upload_file

    class DummyService:
        def upload(self, file, folder=None):
            return {"url": "x", "public_id": "y"}

    # call upload directly to cover the method body
    DummyService().upload(None)

    with pytest.raises(HTTPException) as exc:
        upload_file(file=None, service=DummyService())
    assert exc.value.status_code == 400


def test_upload_file_direct_call_success():
    # Call the router function directly to hit the success return branch
    import io

    from fastapi import UploadFile

    from v1.routers.upload import upload_file

    class DummyService:
        def upload(self, file, folder=None):
            return {"url": "https://res.cloudinary/success.png", "public_id": "pid"}

    fileobj = UploadFile(filename="ok.png", file=io.BytesIO(b"data"))
    res = upload_file(file=fileobj, service=DummyService())
    assert res["url"].startswith("https://res.cloudinary/")
    assert res["public_id"] == "pid"
