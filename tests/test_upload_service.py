import io

import cloudinary.uploader
import pytest
from fastapi import UploadFile

from core.services.upload_service import UploadService, get_upload_service


def test_upload_service_calls_cloudinary(monkeypatch):
    expected = {"secure_url": "https://res.cloudinary/test.png", "public_id": "p123"}

    def fake_upload(fileobj, **opts):
        # ensure we receive a file-like object
        assert hasattr(fileobj, "read")
        return expected

    monkeypatch.setattr(cloudinary.uploader, "upload", fake_upload)

    svc = UploadService("cloud", "key", "secret")
    file = UploadFile(filename="test.png", file=io.BytesIO(b"abc"))
    r = svc.upload(file, folder="myfolder")
    assert r["url"] == expected["secure_url"]
    assert r["public_id"] == expected["public_id"]


def test_get_upload_service_requires_env(monkeypatch):
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)
    monkeypatch.delenv("CLOUDINARY_API_KEY", raising=False)
    monkeypatch.delenv("CLOUDINARY_API_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        get_upload_service()
