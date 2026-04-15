from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from core.middleware.admin_auth import verify_admin
from core.services.upload_service import UploadService, get_upload_service

router = APIRouter(prefix="/media", tags=["Media"])


@router.post("/upload", dependencies=[Depends(verify_admin)])
def upload_file(
    file: Annotated[UploadFile, File(...)],
    service: Annotated[UploadService, Depends(get_upload_service)],
):
    """Upload a file to Cloudinary and return the public URL and id. (Admin only)"""
    if not file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No file uploaded"
        )
    try:
        result = service.upload(file)
        return {"url": result["url"], "public_id": result["public_id"]}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        ) from e
