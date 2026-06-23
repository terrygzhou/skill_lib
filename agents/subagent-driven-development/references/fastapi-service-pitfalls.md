# FastAPI Service Layer Pitfalls

Discovered during EV Dealership Management MVP (2026-06-18).

## structlog-style logging crash

**Symptom:** `TypeError: Logger._log() got an unexpected keyword argument 'role'`

**Cause:** Generated code uses structlog-style keyword logging:
```python
logger.info("Created notification", role=role, message=message)  # CRASHES
```

Python stdlib `logging` does NOT accept keyword arguments. This is structlog/structlog-standard-library syntax.

**Fix — use format strings:**
```python
logger.info("Created notification for role=%s: %s", role, message)  # OK
```

**Rule:** Any service file created by a subagent must be checked for `logger.info(...`, `logger.error(...`, `logger.warning(...` calls that use keyword args. Replace all with `%s`-style formatting before deploying.

## Schema inheritance trap on PATCH

**Symptom:** 422 Unprocessable Entity on PATCH requests even with valid partial data.

**Cause:** PATCH update schemas inherit from base schemas, making all base fields required:
```python
class VehicleUpdate(VehicleBase):  # All base fields become REQUIRED
    status: Optional[str] = None
```

**Fix — declare fields explicitly:**
```python
class VehicleUpdate(BaseModel):
    status: Optional[str] = None
    version: Optional[int] = None
```

**Rule:** PATCH/PUT update schemas must NEVER inherit from create schemas. They must explicitly declare only the mutable fields, all Optional.

## Middleware bypass path mismatch

**Symptom:** 403 Forbidden on routes that should be public.

**Cause:** Middleware checks `/auth/token` but FastAPI router prefix mounts it as `/api/v1/auth/token`.

**Fix:** Check the FULL mounted path in middleware bypass lists:
```python
if request.url.path in ["/health", "/api/v1/auth/token"]:
    return await call_next(request)
```

## Notification wiring incompleteness

**Pattern:** Subagents create service-layer files but leave router-level integration unfinished.

**Fix checklist after subagent completes service work:**
1. Verify `from app.services.notifications import notify_xxx` imports exist in routers
2. Verify `await notify_xxx(db, obj, current_user)` calls exist in every relevant endpoint
3. Verify `await db.commit()` follows the notification call (notifications use `db.add()`)
4. Verify notification model is registered in `models.py` and has proper schema in `schemas.py`
