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


def test_openapi_document_matches_the_committed_client() -> None:
    app = create_app()
    schema = app.openapi()
    assert schema["openapi"] == "3.1.0"
    assert schema["paths"]["/health/live"]["get"]["operationId"] == "health_liveness"
    assert (
        schema["paths"]["/api/v1/auth/register"]["post"]["operationId"] == "identity_register_user"
    )
    committed = OPENAPI_PATH.read_text(encoding="utf-8")
    assert committed == export_openapi(app)
    assert committed == canonical_openapi(json.loads(committed))
