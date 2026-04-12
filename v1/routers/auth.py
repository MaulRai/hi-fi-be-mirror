from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from core.schemas.auth import (
    LoginRequest,
    LoginSuccessResponse,
    LogoutResponse,
    VerifyResponse,
)
from core.services.auth_service import (
    AuthError,
    AuthInvalidCredentialsError,
    AuthRateLimitError,
    AuthService,
    get_auth_service,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header wajib diisi.")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer token tidak valid.")

    return token.strip()


def _auth_error_response(error: AuthError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content=error.to_response())


@router.post("/login", response_model=LoginSuccessResponse)
def login(
    payload: LoginRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> LoginSuccessResponse | JSONResponse:
    client_ip = request.client.host if request.client else None
    try:
        return service.login(
            email=payload.email,
            password=payload.password,
            client_ip=client_ip,
        )
    except (AuthRateLimitError, AuthInvalidCredentialsError) as error:
        return _auth_error_response(error)


@router.post("/logout", response_model=LogoutResponse)
def logout(
    service: Annotated[AuthService, Depends(get_auth_service)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> LogoutResponse | JSONResponse:
    try:
        token = _extract_bearer_token(authorization)
        return service.logout(token)
    except AuthError as error:
        return _auth_error_response(error)


@router.get("/verify", response_model=VerifyResponse)
def verify(
    service: Annotated[AuthService, Depends(get_auth_service)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> VerifyResponse | JSONResponse:
    try:
        token = _extract_bearer_token(authorization)
        return service.verify_token(token)
    except AuthError as error:
        return _auth_error_response(error)
