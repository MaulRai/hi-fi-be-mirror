import re
from typing import Any

DEFAULT_MAX_SLUG_LEN = 200
DEFAULT_MAX_TITLE_LEN = 300


class InputValidator:
    """Basic input validation and sanitization helpers to reduce injection risk.

    These functions perform strict allow-list validation on common input shapes
    used by LayoutService. They are defensive and raise ValueError on invalid
    inputs so callers can handle them appropriately.
    """

    SLUG_RE = re.compile(r"^[a-z0-9\-_/]{1,%d}$" % DEFAULT_MAX_SLUG_LEN)
    ID_RE = re.compile(r"^[A-Za-z0-9\-_:]{1,128}$")

    @classmethod
    def validate_slug(cls, slug: Any) -> str:
        if not isinstance(slug, str):
            raise ValueError("slug must be a string")
        s = slug.strip()
        if not s:
            raise ValueError("slug cannot be empty")
        if len(s) > DEFAULT_MAX_SLUG_LEN:
            raise ValueError("slug too long")
        if not cls.SLUG_RE.match(s):
            raise ValueError("slug contains invalid characters")
        return s

    @classmethod
    def validate_id(cls, idv: Any) -> str:
        if not isinstance(idv, str):
            raise ValueError("id must be a string")
        v = idv.strip()
        if not v:
            raise ValueError("id cannot be empty")
        if not cls.ID_RE.match(v):
            raise ValueError("id contains invalid characters")
        return v

    @classmethod
    def validate_sort_order(cls, sort_order: Any) -> int:
        try:
            so = int(sort_order)
        except Exception as e:
            raise ValueError("sort_order must be an integer") from e
        if so < 0:
            raise ValueError("sort_order must be non-negative")
        return so

    @classmethod
    def validate_text_field(
        cls, value: Any, max_len: int = DEFAULT_MAX_TITLE_LEN
    ) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("text field must be a string")
        v = value.strip()
        if len(v) > max_len:
            raise ValueError("text field too long")
        return v

    @classmethod
    def sanitize_page_create(cls, page_data: Any) -> None:
        # Best-effort validation based on expected attributes
        slug = getattr(page_data, "slug", None)
        if slug is not None:
            cls.validate_slug(slug)
        title = getattr(page_data, "title", None)
        if title is not None:
            cls.validate_text_field(title)
