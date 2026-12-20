"""CLI entry that dumps OpenAPI without living inside the core layer."""

import sys

from app.core.openapi_export import export_openapi
from app.main import app


def main() -> None:
    sys.stdout.write(export_openapi(app))


if __name__ == "__main__":
    main()
