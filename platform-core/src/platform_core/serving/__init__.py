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
from platform_core.serving.onnx_runtime import (
    ONNXExportReport,
    ONNXPredictor,
    export_and_quantize_onnx,
)

__all__ = [
    "AuthConfig",
    "CacheBackend",
    "HealthResponse",
    "InMemoryTTLCache",
    "ONNXExportReport",
    "ONNXPredictor",
    "RedisCacheBackend",
    "Role",
    "TokenPayload",
    "batch_items",
    "build_protected_predict_router",
    "create_access_token",
    "create_base_app",
    "decode_access_token",
    "export_and_quantize_onnx",
    "make_role_dependency",
]
