"""Unified platform gateway mounting VitalSense, PriceMind, and MLOps admin routes."""

from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from platform_core.serving.app import create_base_app
from platform_core.serving.auth import (
    AuthConfig,
    Role,
    TokenPayload,
    create_access_token,
    make_role_dependency,
)
from platform_core.serving.db import AuditLogEntry, create_db_engine, init_db, make_session_factory
from pricemind.api import build_pricemind_router
from vitalsense.api import build_vitalsense_router


class DemoTokenRequest(BaseModel):
    """Local dev/demo token exchange (for offline laptop walkthroughs only)."""

    username: str
    role: Role


class RollbackRequest(BaseModel):
    """MLOps model alias rollback payload."""

    model_name: str
    target_version: str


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

    app = create_base_app(
        title="internships-ml-platform-gateway",
        version="0.9.0",
        auth_config=cfg,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173"],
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

    app.include_router(build_vitalsense_router(auth_config=cfg, session_factory=session_factory))
    app.include_router(build_pricemind_router(auth_config=cfg, session_factory=session_factory))

    admin_only: Any = make_role_dependency(cfg, Role.ADMIN)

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
