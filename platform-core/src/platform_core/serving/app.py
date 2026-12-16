"""FastAPI serving factory, health/readiness probes, and micro-batching utilities."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel

from platform_core.serving.auth import AuthConfig, Role, TokenPayload, make_role_dependency
from platform_core.serving.cache import CacheBackend, InMemoryTTLCache


class HealthResponse(BaseModel):
    """Standardized liveness/readiness probe payload."""

    status: str
    service: str
    version: str


def batch_items[T](items: list[T], max_batch_size: int = 32) -> list[list[T]]:
    """Split inference payloads into deterministic bounded micro-batches."""
    if max_batch_size <= 0:
        raise ValueError("max_batch_size must be >= 1")
    return [items[i : i + max_batch_size] for i in range(0, len(items), max_batch_size)]


def create_base_app(
    *,
    title: str = "ml-platform-api",
    version: str = "0.1.0",
    auth_config: AuthConfig | None = None,
    cache_backend: CacheBackend | None = None,
    ready_check: Callable[[], bool] | None = None,
) -> FastAPI:
    """Construct a FastAPI application with standardized probes, cache, and auth state."""
    app = FastAPI(title=title, version=version)
    app.state.cache = cache_backend or InMemoryTTLCache()
    app.state.auth_config = auth_config

    @app.get("/health", response_model=HealthResponse, tags=["probes"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok", service=title, version=version)

    @app.get("/ready", response_model=HealthResponse, tags=["probes"])
    def ready() -> HealthResponse:
        if ready_check is not None and not ready_check():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service dependencies are not ready",
            )
        return HealthResponse(status="ready", service=title, version=version)

    return app


def build_protected_predict_router(
    *,
    auth_config: AuthConfig,
    allowed_roles: tuple[Role, ...],
    predict_fn: Callable[[dict[str, Any], TokenPayload], dict[str, Any]],
) -> APIRouter:
    """Build an RBAC-protected `/predict` router for ML services."""
    router = APIRouter(tags=["inference"])
    role_dep: Any = make_role_dependency(auth_config, *allowed_roles)

    @router.post("/predict")
    def predict(
        payload: dict[str, Any],
        claims: TokenPayload = Depends(role_dep),  # noqa: B008
    ) -> dict[str, Any]:
        return predict_fn(payload, claims)

    return router
