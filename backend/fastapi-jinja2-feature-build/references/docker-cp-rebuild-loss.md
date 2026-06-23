# Docker Build vs `docker cp` Recovery

## Problem
When working with Docker containers for FastAPI apps:

1. You modify files inside a running container via `docker cp host_file container:/app/path`
2. Later you run `docker compose build` or `docker compose up -d --build`
3. **ALL changes made via `docker cp` are LOST** — the image is rebuilt from `COPY . .` which copies from the HOST filesystem
4. Container restarts serve the OLD code, causing endpoints that existed in the container to 404 or crash

## Root Cause
`Dockerfile` has `COPY . .` which bakes the current host directory into the image. `docker compose build` rebuilds from host disk, completely replacing the container filesystem. Files added via `docker cp` only exist in the running container layer, not in the host directory.

## Fix
**Always write router files to the host filesystem BEFORE building:**

```bash
# WRONG — edits only inside container
docker cp host_file glory_customer_app-api-1:/app/app/routers/hire.py
docker compose build api  # ← destroys the above!

# CORRECT — write to host first, then build
# (Agent writes files to /home/terry/workspace/projects/glory_customer_app/app/routers/hire.py)
docker compose build api
```

**Rule:** Never use `docker cp` for Python source code changes that will persist. Use `docker cp` ONLY for emergency template hotfixes on a container that won't be rebuilt.

## Verification Pattern
After writing a new router file to the host:
```bash
# Confirm the file exists on the host
ls -la app/routers/<new_router>.py

# Confirm __init__.py exports it
grep "<new_router>" app/routers/__init__.py

# Rebuild and verify the container has it
docker compose build api && docker compose up -d api
docker exec <container> ls /app/app/routers/<new_router>.py
```

## Related: `__init__.py` Export Mismatch
If `main.py` imports routers from `app.routers` (e.g. `from app.routers import vehicle_config_router`), the `__init__.py` MUST export every router that `main.py` imports. An orphaned router file on disk without a corresponding export in `__init__.py` causes `ImportError` on startup.

**Fix:** Ensure `__init__.py` has:
```python
from app.routers.vehicle_config import router as vehicle_config_router
```
And lists it in `__all__`.
