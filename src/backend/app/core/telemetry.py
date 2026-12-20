"""OpenTelemetry setup without a third-party APM (OQ-TECH-06 stays Open).

An OTLP exporter is attached only when ``OTEL_EXPORTER_OTLP_ENDPOINT`` is set.
Sentry, Datadog, and other vendor exporters are not imported.
"""

from __future__ import annotations

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from app.core.config import Settings

_configured = False


def configure_telemetry(settings: Settings, app: FastAPI | None = None) -> None:
    global _configured
    if _configured:
        if app is not None:
            FastAPIInstrumentor.instrument_app(app)
        return

    provider = TracerProvider(
        resource=Resource.create({"service.name": settings.otel_service_name})
    )
    endpoint = settings.otel_exporter_otlp_endpoint.strip()
    if endpoint:
        # Imported lazily so a blank endpoint never loads a vendor exporter path.
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    trace.set_tracer_provider(provider)
    SQLAlchemyInstrumentor().instrument(enable_commenter=False)
    RedisInstrumentor().instrument()
    if app is not None:
        FastAPIInstrumentor.instrument_app(app)
    _configured = True


def reset_telemetry_for_tests() -> None:
    """Test helper. Production boot calls configure_telemetry once."""

    global _configured
    _configured = False
