#!/usr/bin/env bash
# Export the FastAPI OpenAPI document and regenerate the TypeScript schema.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
openapi_path="${root}/src/frontend/src/lib/api-client/openapi.json"
schema_path="${root}/src/frontend/src/lib/api-client/schema.d.ts"

cd "${root}/src/backend"
uv run python -m app.core.openapi_export > "${openapi_path}"

cd "${root}/src/frontend"
npx openapi-typescript "${openapi_path}" -o "${schema_path}"
