from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.middleware.admin_auth import verify_admin
from core.schemas.layout import ArticleSection, SnippetSection
from v1.routers.layout import get_layout_service, router

app = FastAPI()
app.include_router(router)


def override_verify_admin():
    return {"id": "admin-1"}


app.dependency_overrides[verify_admin] = override_verify_admin


def test_create_snippet_section_success():
    mock_service = MagicMock()

    snippet = SnippetSection(
        id="snippet-1",
        name="hello",
        desc="world",
        type="SNIPPET",
        sortOrder=1,
        isActive=True,
    )
    mock_service.create_section.return_value = snippet

    app.dependency_overrides[get_layout_service] = lambda: mock_service

    client = TestClient(app)
    payload = {"name": "hello", "desc": "world", "type": "SNIPPET", "buttons": {}}

    res = client.post("/content/page/test-page/section/snippet", json=payload)
    assert res.status_code == 200
    assert res.json()["name"] == "hello"


def test_create_snippet_section_type_error():
    mock_service = MagicMock()

    article = ArticleSection(
        id="art-1",
        name="helloart",
        body="world",
        type="ARTICLE",
        sortOrder=1,
        isActive=True,
    )
    mock_service.create_section.return_value = article

    app.dependency_overrides[get_layout_service] = lambda: mock_service

    client = TestClient(app)
    payload = {"name": "hello", "desc": "world", "type": "SNIPPET"}

    with pytest.raises(TypeError, match="Expected SnippetSection, got different type"):
        client.post("/content/page/test-page/section/snippet", json=payload)


def test_create_snippet_section_value_error():
    mock_service = MagicMock()
    mock_service.create_section.side_effect = ValueError("Some value error")

    app.dependency_overrides[get_layout_service] = lambda: mock_service

    client = TestClient(app)
    payload = {"name": "hello", "desc": "world", "type": "SNIPPET"}

    res = client.post("/content/page/test-page/section/snippet", json=payload)
    assert res.status_code == 404
    assert res.json()["detail"] == "Some value error"
