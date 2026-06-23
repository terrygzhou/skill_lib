# Docker Internal Networking: localhost vs container name

## Context
Seed script runs inside the API container and calls the API via HTTP. The API listens on internal port 8000, but the host maps it to port 8010.

## Problem
`httpx.ConnectError: Connection refused` when calling `http://localhost:8010/api/v1/...` from inside the container.

## Root Cause
From inside a Docker container, `localhost` resolves to the container itself. Port 8010 is a host-mapped port — not exposed within the Docker network. The API listens on internal port 8000.

## Resolution
```python
# WRONG — host-mapped port from inside container
BASE = "http://localhost:8010/api/v1"  # port 8010 not bound inside container

# CORRECT — container name + internal port
BASE = "http://mvp_output-api-1:8000/api/v1"
```

## General Rule
- **From inside a container:** Address other containers by Docker network name + internal port.
- **From the host:** Use `localhost` + host-mapped port.
- **Always verify:** `docker network inspect <network>` to confirm containers are on the same network.

## Related
- `fastapi-jinja2-feature-build` — seed scripts running inside containers
- `gloryev-deployment-audit.md` — deployment verification patterns
