# Docker Container Script Execution

## Problem

App runs inside a Docker container. You need to run a Python script that imports from the app's module tree (e.g., `from app.database import Base`).

The project's `scripts/` directory is NOT volume-mounted — only `./app:/app/app` is.

## Solution

```bash
# 1. Copy the script into the container
docker cp ./scripts/seed.py <container-name>:/app/scripts/seed.py

# 2. Run with PYTHONPATH so project modules resolve
docker exec <container-name> sh -c "PYTHONPATH=/app python scripts/seed.py"
```

## Pitfalls

### ModuleNotFoundError
Without `PYTHONPATH=/app`, Python adds the script's directory (`/app/scripts`) to `sys.path`, not the project root (`/app`). So `from app.database import Base` fails.

### /proc/<pid>/environ is unreadable
Cannot read environment variables of root-owned Docker processes from the host:
```
cat /proc/1751044/environ  # → Permission denied or empty
```
Use `docker exec <container> env` instead.

### Finding the right container
```bash
docker ps | grep -E 'api|app'
# Look for container names like mvp_output-api-1
```

### docker compose exec (preferred)

`docker compose exec` is cleaner than finding container names — it resolves the service name:

```bash
# Copy script into ./app/ (which is volume-mounted), then run
cp ./seed_data.py ./app/seed_data.py
docker compose -f docker-compose.yml exec api python app/seed_data.py
```

Or run inline without copying:

```bash
docker compose exec api python -c "
import asyncio; import sys
sys.path.insert(0, '/app')
exec(open('/app/app/seed_data.py').read())
"
```

### Scripts Outside ./app/ Are NOT Mounted

Docker Compose typically mounts only `./app:/app/app`. Scripts at the project root (`./seed_data.py`, `./tests/`) are invisible inside the container. Either:
1. Place scripts inside `./app/` so they get auto-mounted
2. Use `docker cp` to copy them in
3. Use inline `python -c` with `exec(open(...).read())`

## Full Seed Script Template

See `scripts/seed_template.py` for a production-ready seeding script.
