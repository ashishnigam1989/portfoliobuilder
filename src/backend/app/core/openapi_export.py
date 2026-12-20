"""Deterministic OpenAPI 3.1 dump for the generated TypeScript client."""

import json
import sys
from typing import Any

from fastapi import FastAPI


def canonical_openapi(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def export_openapi(app: FastAPI) -> str:
    return canonical_openapi(app.openapi())


def main() -> None:
    from app.main import app

    sys.stdout.write(export_openapi(app))


if __name__ == "__main__":
    main()
