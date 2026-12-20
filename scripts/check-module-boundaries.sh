#!/usr/bin/env bash
# Fail when a Python import violates the module DAG in DOC-P3-02.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "${root}/src/backend"
uv run lint-imports
