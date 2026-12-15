"""Prometheus metrics registry and FastAPI observability middleware."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from platform_core.observability.tracing import (
    InMemorySpanBuffer,
    build_local_tracer_provider,
)

DEFAULT_P50_BUDGET_MS: float = 25.0
DEFAULT_P95_BUDGET_MS: float = 80.0


class PlatformMetrics:
    """Isolated Prometheus metric registry tracking API latency and model drift."""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        self.registry = registry or CollectorRegistry()
        self.http_requests_total = Counter(
            "mlplatform_http_requests_total",
            "Total HTTP requests processed by platform APIs",
            ["method", "path", "status"],
            registry=self.registry,
        )
        self.http_request_duration_seconds = Histogram(
            "mlplatform_http_request_duration_seconds",
            "HTTP request latency distribution in seconds",
            ["method", "path"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.08, 0.15, 0.3, 0.75, 1.5),
            registry=self.registry,
        )
        self.model_degraded_status = Gauge(
            "mlplatform_model_degraded_status",
            "Model drift degradation flag (1=degraded, 0=healthy)",
            ["model_name"],
            registry=self.registry,
        )
        self.model_drift_share = Gauge(
            "mlplatform_model_drift_share",
            "Fraction of monitored features drifting under Evidently/PSI checks",
            ["model_name"],
            registry=self.registry,
        )
        self.latency_budget_violations_total = Counter(
            "mlplatform_latency_budget_violations_total",
            "Requests exceeding documented p95 serving latency budget",
            ["path"],
            registry=self.registry,
        )

    def set_model_health(self, model_name: str, *, degraded: bool, drift_share: float) -> None:
        """Update Prometheus gauges for model degradation and drift share."""
        self.model_degraded_status.labels(model_name=model_name).set(1.0 if degraded else 0.0)
        self.model_drift_share.labels(model_name=model_name).set(round(float(drift_share), 4))

    def render_prometheus(self) -> bytes:
        """Render current metrics in Prometheus text exposition format."""
        return generate_latest(self.registry)


def attach_observability(
    app: FastAPI,
    *,
    service_name: str = "internships-ml-platform-gateway",
    p95_budget_ms: float = DEFAULT_P50_BUDGET_MS * 3.2,
    metrics: PlatformMetrics | None = None,
) -> tuple[PlatformMetrics, TracerProvider, InMemorySpanBuffer]:
    """Attach OpenTelemetry spans, Prometheus `/metrics`, and latency budget tracking."""
    platform_metrics = metrics or PlatformMetrics()
    tracer_provider, span_buffer = build_local_tracer_provider(service_name=service_name)
    tracer = tracer_provider.get_tracer(service_name)

    app.state.metrics = platform_metrics
    app.state.tracer_provider = tracer_provider
    app.state.span_buffer = span_buffer

    @app.middleware("http")
    async def _observability_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        start = time.perf_counter()
        path = request.url.path
        method = request.method
        with tracer.start_as_current_span(f"{method} {path}") as span:
            span.set_attribute("http.method", method)
            span.set_attribute("http.target", path)
            response = await call_next(request)
            elapsed_s = max(0.0, time.perf_counter() - start)
            elapsed_ms = elapsed_s * 1000.0
            span.set_attribute("http.status_code", response.status_code)
            span.set_attribute("mlplatform.latency_ms", round(elapsed_ms, 3))

            platform_metrics.http_requests_total.labels(
                method=method,
                path=path,
                status=str(response.status_code),
            ).inc()
            platform_metrics.http_request_duration_seconds.labels(
                method=method,
                path=path,
            ).observe(elapsed_s)
            if elapsed_ms > p95_budget_ms:
                platform_metrics.latency_budget_violations_total.labels(path=path).inc()

            ctx = span.get_span_context()
            trace_hex = f"{ctx.trace_id:032x}" if ctx.trace_id else "0" * 32
            response.headers["X-Trace-Id"] = trace_hex
            response.headers["X-Request-Latency-Ms"] = f"{elapsed_ms:.2f}"
            return response

    @app.get("/metrics", tags=["observability"], include_in_schema=True)
    def prometheus_metrics() -> Any:
        return Response(
            content=platform_metrics.render_prometheus(),
            media_type=CONTENT_TYPE_LATEST,
        )

    return platform_metrics, tracer_provider, span_buffer
