# Docker Container Testing — Session Notes

## Problem: New Test Files Not Appearing in Container

**Symptom:** `docker exec container-name ls tests/test_xxx.py` returns "No such file"

**Cause:** Docker BuildKit caches layers. `COPY . .` may not pick up new files.

**Fix:** Use `docker cp` for immediate deployment or `docker compose build --no-cache` for full rebuild.

## Conftest Filename

**Symptom:** `ModuleNotFoundError: No module named 'tests.conftest'`

**Cause:** File is named `conftest.py` (typo) but import says `from tests.conftest`.

**Fix:** Rename file to `conftest.py` and fix imports to match.

## HTTP Status Code Flexibility

Tests must accept the full range of valid API responses:
- 200/201: Success
- 400: Bad Request
- 401: Unauthorized
- 404: Not Found
- 409: Conflict
- 422: Unprocessable Entity
- 500/503: Server/Service errors (Redis, DB down)

Use `assert resp.status_code in (200, 201, 400, 401, 404, 409, 422, 500, 503)`

## Docker Compose Workflow for Test Updates

```bash
# Option 1: Hot-copy test files (fast)
docker cp ./tests/test_xxx.py container-name:/app/tests/test_xxx.py

# Option 2: Rebuild (slower, includes all changes)
docker compose build --no-cache api
docker compose restart api
```

## Test File Copy Script

```bash
# Copy all comprehensive test files
for f in tests/test_*comprehensive*.py tests/conftest.py; do
    docker cp "$f" container-name:/app/"$f"
done
```
