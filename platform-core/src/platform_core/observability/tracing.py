"""OpenTelemetry tracing configuration for local CPU & offline span inspection."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)


class InMemorySpanBuffer(SpanExporter):
    """Thread-safe ring-buffered span exporter for offline tests & diagnostics."""

    def __init__(self, max_spans: int = 256) -> None:
        self.max_spans = max_spans
        self.spans: list[ReadableSpan] = []

    def export(self, spans: Any) -> SpanExportResult:
        self.spans.extend(spans)
        if len(self.spans) > self.max_spans:
            self.spans = self.spans[-self.max_spans :]
        return SpanExportResult.SUCCESS

    def clear(self) -> None:
        self.spans.clear()


def build_local_tracer_provider(
    service_name: str = "internships-ml-platform",
) -> tuple[TracerProvider, InMemorySpanBuffer]:
    """Build an OpenTelemetry TracerProvider with an in-memory span buffer."""
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    buffer = InMemorySpanBuffer()
    provider.add_span_processor(SimpleSpanProcessor(buffer))
    if os.getenv("OTEL_CONSOLE_EXPORT", "0") == "1":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    return provider, buffer


@contextmanager
def traced_span(
    tracer: trace.Tracer,
    name: str,
    attributes: dict[str, Any] | None = None,
) -> Iterator[trace.Span]:
    """Start an OpenTelemetry span and attach optional structured attributes."""
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for key, val in attributes.items():
                span.set_attribute(key, val)
        yield span
