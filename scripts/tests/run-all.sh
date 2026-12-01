#!/usr/bin/env bash
set -Eeuo pipefail

CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
exec python3 -m pytest scripts/tests/ mcp/tests/ "$@"
