# Docker cp Recovery Pattern

**Trigger:** `git reset --hard HEAD` destroyed uncommitted changes; running container still has the latest code.

---

## The Problem

```
git reset --hard HEAD  # OOPS — destroyed all uncommitted changes
ls app/models/hiring.py  # No such file
docker exec mvp_output-api-1 ls /app/app/models/hiring.py  # EXISTS in container
```

The container was built from the latest code, but the host filesystem was reset to the last commit.

---

## The Fix: `docker cp`

```bash
# Copy a single file from container to host
docker cp mvp_output-api-1:/app/app/models/hiring.py \
  /path/to/project/mvp_output/app/models/hiring.py

# Copy all changed files
for f in app/models/hiring.py app/routers/hiring.py app/services/hiring_service.py \
        app/templates/hire.html app/templates/hire_detail.html app/templates/hire_confirmation.html \
        tests/test_hiring.py tests/test_uat_hiring.py seed/scripts/seed_all.py; do
  docker cp mvp_output-api-1:/app/$f /path/to/project/mvp_output/$f
done
```

---

## Script for Bulk Recovery

```python
#!/usr/bin/env python3
"""Recover files from Docker container to host."""
import subprocess, os

BASE = "/path/to/project/mvp_output"
CONTAINER = "mvp_output-api-1"

FILES = [
    "app/models/hiring.py",
    "app/schemas/hiring.py",
    # ... all changed files ...
]

for f in FILES:
    host_path = f"{BASE}/{f}"
    os.makedirs(os.path.dirname(host_path), exist_ok=True)
    subprocess.run(f"docker cp {CONTAINER}:/app/{f} {host_path}", shell=True)
    print(f"✓ {f}")
```

---

## Prevention

1. **Commit before `git reset`** — always verify with `git status` first
2. **Use `git stash`** — temporarily unstage changes without losing them
3. **Recovery is last resort** — `docker cp` only works if the container was built from the changed code

---

## When It Won't Work

- Container was rebuilt without the changes (`docker compose up --build` ran after reset)
- File was deleted from the container too
- Container was removed (`docker compose down -v`)

**If none of the above applies, `docker cp` is your recovery path.**
