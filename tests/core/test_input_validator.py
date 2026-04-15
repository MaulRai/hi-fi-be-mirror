import pytest

from core.services.input_validator import (
    DEFAULT_MAX_SLUG_LEN,
    DEFAULT_MAX_TITLE_LEN,
    InputValidator,
)


def test_validate_slug():
    assert InputValidator.validate_slug("valid-slug_123") == "valid-slug_123"


def test_validate_slug_invalid():
    with pytest.raises(ValueError, match="slug must be a string"):
        InputValidator.validate_slug(123)
    with pytest.raises(ValueError, match="slug cannot be empty"):
        InputValidator.validate_slug("   ")
    with pytest.raises(ValueError, match="slug too long"):
        InputValidator.validate_slug("a" * (DEFAULT_MAX_SLUG_LEN + 1))
    with pytest.raises(ValueError, match="slug contains invalid characters"):
        InputValidator.validate_slug("invalid slug!")


def test_validate_id():
    assert InputValidator.validate_id("valid-ID_123:abc") == "valid-ID_123:abc"


def test_validate_id_invalid():
    with pytest.raises(ValueError, match="id must be a string"):
        InputValidator.validate_id(123)
    with pytest.raises(ValueError, match="id cannot be empty"):
        InputValidator.validate_id("   ")
    with pytest.raises(ValueError, match="id contains invalid characters"):
        InputValidator.validate_id("invalid id!")


def test_validate_sort_order():
    assert InputValidator.validate_sort_order(5) == 5
    assert InputValidator.validate_sort_order("10") == 10


def test_validate_sort_order_invalid():
    with pytest.raises(ValueError, match="sort_order must be an integer"):
        InputValidator.validate_sort_order("abc")
    with pytest.raises(ValueError, match="sort_order must be non-negative"):
        InputValidator.validate_sort_order(-1)


def test_validate_text_field():
    assert (
        InputValidator.validate_text_field("Valid text 123!@#") == "Valid text 123!@#"
    )
    assert InputValidator.validate_text_field(None) == ""


def test_validate_text_field_invalid():
    with pytest.raises(ValueError, match="text field must be a string"):
        InputValidator.validate_text_field(123)
    with pytest.raises(ValueError, match="text field too long"):
        InputValidator.validate_text_field("a" * (DEFAULT_MAX_TITLE_LEN + 1))


class DummyPageData:
    def __init__(self, slug=None, title=None):
        self.slug = slug
        self.title = title


def test_sanitize_page_create():
    page = DummyPageData(slug="valid-slug", title="Valid Title")
    InputValidator.sanitize_page_create(page)

    page_no_slug = DummyPageData(title="Valid title")
    InputValidator.sanitize_page_create(page_no_slug)

    page_no_title = DummyPageData(slug="valid-slug")
    InputValidator.sanitize_page_create(page_no_title)


def test_sanitize_page_create_invalid():
    page = DummyPageData(slug="invalid slug!", title="Valid Title")
    with pytest.raises(ValueError, match="slug contains invalid characters"):
        InputValidator.sanitize_page_create(page)
