#!/usr/bin/env bash
# Recover files from a running Docker container to the host filesystem.
# Use case: git reset --hard destroyed uncommitted changes, container still has them.
#
# Usage:
#   ./scripts/recover_from_container.sh <container_name> <host_dir> <file1> [file2] ...
#
# Example:
#   ./scripts/recover_from_container.sh mvp_output-api-1 ./mvp_output app/models/hiring.py app/main.py

set -euo pipefail

CONTAINER="${1:?Usage: $0 <container> <host_dir> <file1> [file2] ...}"
HOST_DIR="${2:?Must provide host directory and at least one file}"
shift 2

for FILE in "$@"; do
    HOST_PATH="${HOST_DIR}/${FILE}"
    mkdir -p "$(dirname "$HOST_PATH")"
    if docker cp "${CONTAINER}:/app/${FILE}" "$HOST_PATH" 2>/dev/null; then
        echo "✓ ${FILE}"
    else
        echo "✗ ${FILE} (skipped)"
    fi
done
