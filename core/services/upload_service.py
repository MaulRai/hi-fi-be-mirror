import os
from typing import Optional

import cloudinary
import cloudinary.uploader
from fastapi import UploadFile


class UploadService:
    """Simple Cloudinary upload wrapper.

    Uses CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET
    from environment to configure the SDK.
    """

    def __init__(self, cloud_name: str, api_key: str, api_secret: str) -> None:
        self.cloud_name = cloud_name
        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
        )

    def upload(self, file: UploadFile, folder: Optional[str] = None) -> dict:
        """Upload a FastAPI UploadFile to Cloudinary and return result dict.

        Returns keys: `url`, `public_id`, and the raw `result` from Cloudinary.
        """
        # cloudinary.uploader.upload accepts a file-like object
        stream = file.file
        options = {}
        if folder:
            options["folder"] = folder
        result = cloudinary.uploader.upload(stream, **options)
        return {
            "url": result.get("secure_url"),
            "public_id": result.get("public_id"),
            "result": result,
        }


def get_upload_service() -> UploadService:
    # os.getenv may return None; ensure we pass concrete `str` values to UploadService
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME") or ""
    api_key = os.getenv("CLOUDINARY_API_KEY") or ""
    api_secret = os.getenv("CLOUDINARY_API_SECRET") or ""
    if not all([cloud_name, api_key, api_secret]):
        raise RuntimeError("Cloudinary configuration missing in environment")
    return UploadService(cloud_name=cloud_name, api_key=api_key, api_secret=api_secret)
