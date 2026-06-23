# Container Startup Crash-Loop Diagnosis

**Session:** 2026-06-07
**Context:** GloryEV garage service build — 7 routers, 34 endpoints, container in restart loop.

## Diagnostic Pattern

```
CRASH LOOP DETECTED → docker logs → identify error → fix → docker compose build + up -d → repeat
```

## Errors Encountered

### ImportError: cannot import name 'auth' from 'app.dependencies'
All 7 garage routers import `auth` from `dependencies.py`. The name didn't exist there.
**Fix:** Added `auth = HTTPBearer()` and `get_auth_data` to `dependencies.py`.

### ImportError: cannot import name 'get_db' from 'app.dependencies'
`get_db` lives in `app/database.py`, not `dependencies.py`.
**Fix:** Split import: `from app.dependencies import auth` + `from app.database import get_db`.

### ImportError: cannot import name 'app' from 'app.main'
Circular import — `main.py` imports router, router imports `app` from `main.py`.
**Fix:** Use local `Limiter` instance per router:
```python
from slowapi import Limiter
from slowapi.util import get_remote_address
limiter = Limiter(key_func=get_remote_address)
```

### KeyError: 'request' (slowapi)
Every `@limiter.limit()` decorated endpoint needs `request: Request` parameter.
**Fix:** Added `request: Request` as first param to all 34 endpoints.

### IndentationError: unexpected indent
Batch script introduced leading spaces on `async def` lines.
**Fix:** Stripped leading whitespace. Verify: `grep '^    async def' file.py` should be empty.

### SyntaxError: duplicate argument 'request'
Batch script ran twice on `service_types.py`.
**Fix:** Removed duplicate `request: Request`. Use `grep -c 'request: Request'` to verify.

### SyntaxError: invalid syntax (missing `):`)
5 functions across 5 files lost the `):` closing paren during batch edits.
**Fix:** Added `):` back. Verify: `python3 -m py_compile file.py`.

### AttributeError: ServiceStatus has no attribute 'PENDING'
Schema default `ServiceStatus.PENDING` but enum only has `SCHEDULED`, `IN_PROGRESS`, `COMPLETED`.
**Fix:** Changed to `ServiceStatus.SCHEDULED`.

### Missing JOIN in list_public_feedback
Query referenced `ServiceRecord.type` without joining `ServiceRecord`.
**Fix:** Added `.join(ServiceRecord, ...)` before `.where(ServiceRecord.type == category)`.

## Resolution
After fixing all issues, container started successfully:
- `docker ps` shows `Up 5 seconds`
- `curl -s http://localhost:8010/api/v1/service-types/` returns 200 with data
- No errors in `docker compose logs`