# Garage Service — Container Startup Debugging Session

**Date:** 2026-06-07
**Context:** Building garage service module for GloryEV_CustomerApp — 6 new entities, 7 routers, 34 endpoints.

## Debugging Sequence

### 1. Missing `auth` export in `dependencies.py`
- **Error:** `ImportError: cannot import name 'auth' from 'app.dependencies'`
- **Root cause:** All 7 garage routers import `auth` from `dependencies.py`, but `auth` was never defined there.
- **Fix:** Added `auth = HTTPBearer()` and `get_auth_data` dependency to `dependencies.py`.

### 2. Wrong import path for `get_db`
- **Error:** `ImportError: cannot import name 'get_db' from 'app.dependencies'`
- **Root cause:** `get_db` lives in `app/database.py`, not `app/dependencies.py`.
- **Fix:** Changed `from app.dependencies import auth, get_db` → `from app.dependencies import auth` + `from app.database import get_db` across all 7 router files.

### 3. Circular import: `from app.main import app`
- **Error:** `ImportError: cannot import name 'app' from partially initialized module 'app.main'`
- **Root cause:** Routers import `app` from `main.py` to get `app.state.limiter`, but `main.py` imports the routers → circular.
- **Fix:** Reverted to local `Limiter` per file:
```python
from slowapi import Limiter
from slowapi.util import get_remote_address
limiter = Limiter(key_func=get_remote_address)
```

### 4. Missing `request: Request` parameter for `slowapi`
- **Error:** `KeyError: 'request'` or `KeyError: 'websocket'` at container startup
- **Root cause:** `@limiter.limit()` requires the decorated function to accept a `Request` parameter.
- **Fix:** Added `request: Request` as first param to all 34 endpoint functions.

### 5. Indentation corruption from batch script
- **Error:** `IndentationError: unexpected indent`
- **Root cause:** Batch script added `request: Request` but also indented the `async def` line by 4 spaces.
- **Fix:** Stripped leading whitespace from all `async def` lines. Verify with:
```bash
grep '^    async def' file.py  # should return nothing
```

### 6. Duplicate `request: Request` parameter
- **Error:** `SyntaxError: duplicate argument 'request' in function definition`
- **Root cause:** `list_service_types` was manually patched first, then the batch script added `request: Request` again.
- **Fix:** Removed the duplicate line. Always check `grep -c 'request: Request' file.py` before re-running batch edits.

### 7. Lost `):` closing paren
- **Error:** `SyntaxError: invalid syntax` on docstring line
- **Root cause:** When batch scripts replace function signatures, the `):` closing line is sometimes dropped. 5 functions across 5 files had this issue.
- **Fix:** Added missing `):` before each docstring. Verify with `python3 -m py_compile file.py`.

## Key Lesson

**Container restart loop diagnosis pattern:**
1. `docker ps` → check container status
2. `docker logs --tail 50` → find the exact error
3. Fix the root cause in source
4. `docker compose build api && docker compose up api -d` → rebuild + restart
5. Repeat until container is `Up` (healthy)

**Rule:** Every source code change requires a container rebuild. The container caches the image — host file changes are invisible until rebuilt.

## Files Modified This Session

- `mvp_output/app/dependencies.py` — added `auth`, `get_auth_data`
- `mvp_output/app/routers/service_types.py` — fixed imports, request param, duplicate, indent, missing `):`
- `mvp_output/app/routers/service_bookings.py` — fixed imports, request param, indent, missing `):`
- `mvp_output/app/routers/service_records.py` — fixed imports, request param, indent, missing `):`
- `mvp_output/app/routers/service_feedback.py` — fixed imports, request param
- `mvp_output/app/routers/service_invoices.py` — fixed imports, request param, indent, missing `):`
- `mvp_output/app/routers/service_reminders.py` — fixed imports, request param, indent, missing `):`
- `mvp_output/app/routers/service_gallery.py` — fixed imports, request param, indent, missing `):`
- `mvp_output/app/schemas/service_record.py` — `ServiceStatus.PENDING` → `ServiceStatus.SCHEDULED`
- `mvp_output/app/services/garage_service.py` — added JOIN in `list_public_feedback`
