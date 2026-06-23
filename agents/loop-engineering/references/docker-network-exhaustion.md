# Docker Network Exhaustion — Address Pool Subnetted

## Symptom
```
✘ Network <project>_default Error
Error response from daemon: all predefined address pools have been fully subnetted
```

## Root Cause
Docker creates a new network per `docker compose` project. When projects are removed via `docker compose down`, the networks are NOT always cleaned up — they become orphaned. Each orphaned network consumes a /24 subnet from the address pool. After ~20+ projects, the pool exhausts.

## Fix
```bash
docker network prune -f
docker system prune -f --volumes
cd <project_dir> && docker compose up -d --build
```

## Diagnostics
```bash
# List all networks (look for stale names)
docker network ls

# Count networks
docker network ls -q | wc -l
```

## Prevention
Run `docker network prune -f` after tearing down old compose projects, especially when iterating on the `loop_engineering` Docker setup.
