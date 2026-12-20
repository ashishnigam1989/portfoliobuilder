"""Committed OpenAPI document matches the running health-only app."""

import json
from pathlib import Path

from app.core.openapi_export import canonical_openapi, export_openapi
from app.main import create_app

OPENAPI_PATH = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "frontend"
    / "src"
    / "lib"
    / "api-client"
    / "openapi.json"
)


def test_openapi_document_matches_health_surface() -> None:
    app = create_app()
    schema = app.openapi()
    assert schema["openapi"] == "3.1.0"
    assert set(schema["paths"]) == {"/health/live", "/health/ready"}
    assert schema["paths"]["/health/live"]["get"]["operationId"] == "health_liveness"
    assert schema["paths"]["/health/ready"]["get"]["operationId"] == "health_readiness"
    committed = OPENAPI_PATH.read_text(encoding="utf-8")
    assert committed == export_openapi(app)
    assert committed == canonical_openapi(json.loads(committed))
