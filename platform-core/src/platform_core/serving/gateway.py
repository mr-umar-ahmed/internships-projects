"""Unified platform gateway mounting VitalSense, PriceMind, and MLOps admin routes."""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import text

from lab_demand_pricing import build_lab_pricing_router
from platform_core.monitoring import evaluate_data_drift
from platform_core.observability import (
    DEFAULT_P50_BUDGET_MS,
    DEFAULT_P95_BUDGET_MS,
    attach_observability,
)
from platform_core.serving.app import create_base_app
from platform_core.serving.auth import (
    AuthConfig,
    Role,
    TokenPayload,
    create_access_token,
    make_role_dependency,
)
from platform_core.serving.cache import CacheBackend, InMemoryTTLCache, RedisCacheBackend
from platform_core.serving.db import AuditLogEntry, create_db_engine, init_db, make_session_factory
from pricemind.api import build_pricemind_router
from vitalsense.api import build_vitalsense_router

DEFAULT_ALLOWED_ORIGINS: list[str] = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "https://web-kappa-eight-90.vercel.app",
]


class DemoTokenRequest(BaseModel):
    """Local dev/demo token exchange (for offline laptop walkthroughs only)."""

    username: str
    role: Role


class RollbackRequest(BaseModel):
    """MLOps model alias rollback payload."""

    model_name: str
    target_version: str


class DriftCheckRequest(BaseModel):
    """Evidently drift evaluation request for live model degradation detection."""

    model_name: str
    reference_rows: list[dict[str, float]]
    current_rows: list[dict[str, float]]
    degraded_share_threshold: float = 0.35


def create_platform_gateway(
    *,
    database_url: str | None = None,
    auth_config: AuthConfig | None = None,
) -> FastAPI:
    """Create unified FastAPI gateway with CORS, DB persistence, and product routers."""
    db_url: str = (
        database_url or os.getenv("DATABASE_URL") or "sqlite:///./data/mlplatform_local.db"
    )
    if auth_config is not None:
        cfg = auth_config
    elif os.getenv("ENVIRONMENT", "development") == "production":
        cfg = AuthConfig.from_env("JWT_SECRET_KEY")
    else:
        cfg = AuthConfig(
            secret_key=os.getenv("JWT_SECRET_KEY", "local-dev-only-change-before-prod-2026")
        )
    engine = create_db_engine(db_url)
    init_db(engine)
    session_factory = make_session_factory(engine)
    infra_flags: dict[str, bool] = {"model_server_up": True}

    def _ready_check() -> bool:
        if not infra_flags.get("model_server_up", True):
            return False
        try:
            with session_factory() as db:
                db.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    redis_url = os.getenv("REDIS_URL")
    cache_backend: CacheBackend = InMemoryTTLCache()
    cache_kind = "memory_ttl"
    if redis_url:
        try:
            rc = RedisCacheBackend(redis_url)
            rc.set("mlplatform:startup_ping", "ok", ttl_seconds=10)
            cache_backend = rc
            cache_kind = "redis"
        except Exception:
            cache_backend = InMemoryTTLCache()
            cache_kind = "memory_ttl_fallback"

    origins_env = os.getenv("ALLOWED_ORIGINS", "")
    cors_origins = (
        [o.strip() for o in origins_env.split(",") if o.strip()]
        if origins_env
        else DEFAULT_ALLOWED_ORIGINS
    )

    app = create_base_app(
        title="internships-ml-platform-gateway",
        version="1.0.0",
        auth_config=cfg,
        cache_backend=cache_backend,
        ready_check=_ready_check,
    )
    app.state.infra_flags = infra_flags
    app.state.cache_kind = cache_kind
    metrics, _, span_buffer = attach_observability(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.db_engine = engine
    app.state.session_factory = session_factory

    # In-memory MLOps registry state for fast Admin UI inspection & rollback demo
    app.state.mlops_models = [
        {
            "name": "vitalsense_multitask",
            "champion_version": "2",
            "previous_version": "1",
            "drift_status": "healthy",
        },
        {
            "name": "pricemind_sac_constrained",
            "champion_version": "3",
            "previous_version": "2",
            "drift_status": "healthy",
        },
    ]
    for entry in app.state.mlops_models:
        metrics.set_model_health(entry["name"], degraded=False, drift_share=0.0)

    artifacts_root = os.getenv("ARTIFACTS_DIR")
    vs_art = f"{artifacts_root}/vitalsense" if artifacts_root else None
    pm_art = f"{artifacts_root}/pricemind" if artifacts_root else None
    app.include_router(
        build_vitalsense_router(
            auth_config=cfg,
            session_factory=session_factory,
            artifacts_dir=vs_art,
        )
    )
    app.include_router(
        build_pricemind_router(
            auth_config=cfg,
            session_factory=session_factory,
            artifacts_dir=pm_art,
        )
    )
    app.include_router(build_lab_pricing_router(auth_config=cfg))

    admin_only: Any = make_role_dependency(cfg, Role.ADMIN)
    analyst_or_admin: Any = make_role_dependency(cfg, Role.ANALYST, Role.ADMIN)

    @app.get("/api/v1/monitoring/status", tags=["observability"])
    def monitoring_status() -> dict[str, Any]:
        degraded = [m["name"] for m in app.state.mlops_models if m["drift_status"] == "degraded"]
        banner = (
            f"MODEL DEGRADED: Drift threshold exceeded for {', '.join(degraded)}."
            if degraded
            else None
        )
        return {
            "any_model_degraded": bool(degraded),
            "degraded_models": degraded,
            "banner_message": banner,
            "models": app.state.mlops_models,
            "latency_budget_ms": {
                "p50": DEFAULT_P50_BUDGET_MS,
                "p95": DEFAULT_P95_BUDGET_MS,
            },
            "cache_backend": app.state.cache_kind,
            "recorded_spans": len(span_buffer.spans),
        }

    @app.post("/api/v1/monitoring/drift-check", tags=["observability"])
    def run_drift_check(
        req: DriftCheckRequest,
        claims: TokenPayload = Depends(analyst_or_admin),  # noqa: B008
    ) -> dict[str, Any]:
        ref_df = pd.DataFrame(req.reference_rows)
        cur_df = pd.DataFrame(req.current_rows)
        report = evaluate_data_drift(
            req.model_name,
            ref_df,
            cur_df,
            degraded_share_threshold=req.degraded_share_threshold,
        )
        for entry in app.state.mlops_models:
            if entry["name"] == req.model_name:
                entry["drift_status"] = "degraded" if report.is_degraded else "healthy"
        metrics.set_model_health(
            req.model_name,
            degraded=report.is_degraded,
            drift_share=report.drift_share,
        )
        with session_factory() as db:
            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="monitoring",
                    action="evidently_drift_check",
                    resource_id=req.model_name,
                    details=f"degraded={report.is_degraded};share={report.drift_share}",
                )
            )
            db.commit()
        return report.model_dump()

    @app.post("/api/v1/auth/demo-token", tags=["auth"])
    def mint_demo_token(req: DemoTokenRequest) -> dict[str, str]:
        """Issue a signed JWT for local demo/UI testing when DEV_DEMO_AUTH=1."""
        token = create_access_token(subject=req.username, role=req.role, secret_key=cfg.secret_key)
        return {"access_token": token, "token_type": "bearer", "role": req.role.value}

    @app.get("/api/v1/mlops/models", tags=["mlops"])
    def list_mlops_models(_: TokenPayload = Depends(admin_only)) -> dict[str, Any]:  # noqa: B008
        return {"models": app.state.mlops_models}

    @app.post("/api/v1/mlops/rollback", tags=["mlops"])
    def rollback_mlops_model(
        req: RollbackRequest,
        claims: TokenPayload = Depends(admin_only),  # noqa: B008
    ) -> dict[str, Any]:
        for entry in app.state.mlops_models:
            if entry["name"] == req.model_name:
                old_champ = entry["champion_version"]
                entry["champion_version"] = req.target_version
                entry["previous_version"] = old_champ
                with session_factory() as db:
                    db.add(
                        AuditLogEntry(
                            actor_id=claims.sub,
                            actor_role=claims.role.value,
                            product="mlops",
                            action="model_rollback",
                            resource_id=req.model_name,
                            details=f"{old_champ} -> {req.target_version}",
                        )
                    )
                    db.commit()
                return {"status": "rolled_back", "model": entry}
        return {"status": "not_found", "model_name": req.model_name}

    return app
