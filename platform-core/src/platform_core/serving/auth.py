"""JWT authentication and role-based access control (RBAC) for FastAPI services."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

_bearer_scheme = HTTPBearer(auto_error=False)


class Role(StrEnum):
    """Supported platform user roles."""

    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"
    SELLER = "seller"
    ANALYST = "analyst"


class TokenPayload(BaseModel):
    """Decoded JWT claims."""

    sub: str
    role: Role
    exp: int


class AuthConfig(BaseModel):
    """JWT verification settings (reads secret from environment or explicit injection)."""

    secret_key: str
    algorithm: str = "HS256"

    @classmethod
    def from_env(cls, env_var: str = "JWT_SECRET_KEY") -> AuthConfig:
        """Load secret key from environment; never fall back to a hardcoded production key."""
        secret = os.getenv(env_var)
        if not secret or len(secret) < 16:
            raise RuntimeError(
                f"Environment variable '{env_var}' must be set (>= 16 chars) for JWT auth."
            )
        return cls(secret_key=secret)


def create_access_token(
    *,
    subject: str,
    role: Role,
    secret_key: str,
    expires_minutes: int = 60,
    algorithm: str = "HS256",
) -> str:
    """Mint a signed JWT for an authenticated platform identity."""
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "role": role.value,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return str(jwt.encode(payload, secret_key, algorithm=algorithm))


def decode_access_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
) -> TokenPayload:
    """Validate signature & expiry and return typed claims."""
    try:
        raw = jwt.decode(token, secret_key, algorithms=[algorithm])
        return TokenPayload.model_validate(raw)
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token",
        ) from exc


def make_role_dependency(auth_config: AuthConfig, *allowed_roles: Role) -> object:
    """Build a FastAPI dependency enforcing authentication and optional RBAC allowlist."""

    def _verify(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
    ) -> TokenPayload:
        if credentials is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing bearer token",
            )
        claims = decode_access_token(
            credentials.credentials,
            secret_key=auth_config.secret_key,
            algorithm=auth_config.algorithm,
        )
        if allowed_roles and claims.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{claims.role.value}' is not authorized for this endpoint",
            )
        return claims

    return _verify
