from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class AuthUser(BaseModel):
    id: int
    email: EmailStr
    role: str | None = None


class LoginSuccessResponse(BaseModel):
    success: Literal[True]
    token: str
    user: AuthUser


class LogoutResponse(BaseModel):
    success: Literal[True]
    message: str


class VerifyResponse(BaseModel):
    success: Literal[True]
    user: AuthUser
