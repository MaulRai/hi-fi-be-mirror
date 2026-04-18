from unittest.mock import MagicMock

import pytest

from core.schemas.layout import SnippetButton, SnippetSection
from core.services.input_validator import InputValidator
from core.services.layout_service import LayoutService


def test_snippet_section_validation():
    btn_dict = {
        "Tombol A": SnippetButton(href="/A", icon="Umbrella", bgColor="990000"),
        "Tombol B": SnippetButton(href="/B"),
    }
    snippet = SnippetSection(
        name="Welcome",
        subtitle="Langkah besar",
        desc="Selamat datang",
        buttons=btn_dict,
    )

    # Should pass without raising ValueError
    InputValidator.sanitize_snippet_section(snippet)

    # Invalid length button text
    btn_dict["A" * 150] = SnippetButton(href="/C")
    snippet_invalid = SnippetSection(name="Welc", desc="desc", buttons=btn_dict)
    with pytest.raises(ValueError, match="text field too long"):
        InputValidator.sanitize_snippet_section(snippet_invalid)


def test_layout_service_create_snippet():
    mock_repo = MagicMock()
    mock_search = MagicMock()

    # Mock finding page
    mock_repo.get_page_by_slug.return_value = MagicMock(sections=[])
    mock_repo.list_sections.return_value = []

    mock_repo.create_section.return_value = "CREATED_SNIPPET"

    service = LayoutService(repository=mock_repo, search_service=mock_search)

    btn_dict = {
        "Tombol A": SnippetButton(href="/A", icon="Umbrella", bgColor="990000"),
    }
    snippet = SnippetSection(
        name="Welcome", subtitle="Subtitle", desc="Selamat datang", buttons=btn_dict
    )

    res = service.create_section("valid-slug", snippet)
    assert res == "CREATED_SNIPPET"

    mock_repo.create_section.assert_called_once_with("valid-slug", snippet)
