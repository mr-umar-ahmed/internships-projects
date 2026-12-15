"""FastAPI serving exports."""

from platform_core.serving.app import (
    HealthResponse,
    batch_items,
    build_protected_predict_router,
    create_base_app,
)
from platform_core.serving.auth import (
    AuthConfig,
    Role,
    TokenPayload,
    create_access_token,
    decode_access_token,
    make_role_dependency,
)
from platform_core.serving.cache import CacheBackend, InMemoryTTLCache, RedisCacheBackend

__all__ = [
    "AuthConfig",
    "CacheBackend",
    "HealthResponse",
    "InMemoryTTLCache",
    "RedisCacheBackend",
    "Role",
    "TokenPayload",
    "batch_items",
    "build_protected_predict_router",
    "create_access_token",
    "create_base_app",
    "decode_access_token",
    "make_role_dependency",
]
