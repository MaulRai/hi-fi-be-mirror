import os
from typing import Annotated

from fastapi import Header, HTTPException

ADMIN_API_KEY: str | None = os.getenv("ADMIN_API_KEY")


def verify_admin(x_admin_key: Annotated[str, Header()] = "") -> bool:
    """FastAPI dependency untuk memvalidasi admin API key.

    Raises:
        HTTPException 503: ADMIN_API_KEY belum dikonfigurasi di server.
        HTTPException 401: Header X-Admin-Key kosong atau tidak dikirim.
        HTTPException 403: Key tidak cocok (Forbidden).
    """
    if not ADMIN_API_KEY or not ADMIN_API_KEY.strip():
        raise HTTPException(
            status_code=503,
            detail="Admin API key belum dikonfigurasi di server.",
        )

    trimmed_key = x_admin_key.strip()

    if not trimmed_key:
        raise HTTPException(
            status_code=401,
            detail="Header X-Admin-Key wajib diisi.",
        )

    if trimmed_key != ADMIN_API_KEY:
        raise HTTPException(
            status_code=403,
            detail="API key tidak valid.",
        )

    return True
