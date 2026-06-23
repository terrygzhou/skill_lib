# Admin App Logging & Audit Patterns

## Structured Logger — Wire PII Filter (struct_logger.py)

```python
import structlog
from app.admin.utils.admin_log_filter import redact_pii

def get_logger():
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            redact_pii,               # MUST be before JSONRenderer
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    return structlog.get_logger()
```

**Pitfall:** Creating `admin_log_filter.py` but never importing it leaves PII in logs. Verify the filter is in the processor chain.

## PII Redaction (admin_log_filter.py)

```python
import re
PII_FIELDS = {"first_name","last_name","phone","email","address_line1","address_line2","city","state","postcode","country","date_of_birth","sex"}

def redact_pii(log_dict):
    result = {}
    for k, v in log_dict.items():
        if k in PII_FIELDS: result[k] = "[REDACTED]"
        elif isinstance(v, dict): result[k] = redact_pii(v)
        elif isinstance(v, str): result[k] = re.sub(r"\b\d{3,}\b", "***", v)
        else: result[k] = v
    return result
```

## Request Logging Middleware (request_logger.py)

NFR-015: Log method, path, status, duration, admin_id.

```python
import time, structlog.contextvars
from starlette.middleware.base import BaseHTTPMiddleware
from app.admin.utils.struct_logger import get_logger
logger = get_logger()

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.perf_counter()
        admin_id = request.session.get("admin_user_id", "anonymous")
        structlog.contextvars.bind_contextvars(admin_id=admin_id)
        try:
            response = await call_next(request)
            dur = round((time.perf_counter() - start) * 1000, 1)
            logger.info("request.complete", method=request.method, path=request.url.path,
                status_code=response.status_code, duration_ms=dur, admin_id=admin_id)
            return response
        except Exception as e:
            dur = round((time.perf_counter() - start) * 1000, 1)
            logger.error("request.error", method=request.method, path=request.url.path,
                duration_ms=dur, admin_id=admin_id, error=str(e))
            raise
        finally:
            structlog.contextvars.clear_contextvars()
```

Wire: `app.add_middleware(RequestLoggingMiddleware)`

**CRITICAL: structlog event arg** — Every `logger.info()`/`logger.error()` call MUST have an event string as the FIRST positional argument before any keyword args. The event string is the log message; kwargs are structured fields.

```python
# ❌ Wrong — kwargs only, crashes with "missing 1 required positional argument: 'event'"
logger.info(request_id=rid, method=method, path=path)
# ✅ Correct — event string first, then kwargs
logger.info(f"{method} {path}", request_id=rid, method=method, path=path)
```

**Pitfall:** `getattr(logger, level, logger.info)` returns a bound logger method. Calling it with kwargs-only crashes. Always pass the event string:
```python
log_fn = getattr(logger, level, logger.info)
log_fn(f"{method} {path}", request_id=rid, ...)  # event string first
```

## Audit Logging Model (models/audit_log.py)

NFR-014: Track admin mutations (status changes, assignments).

```python
from sqlalchemy import String, ForeignKey, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as pg_UUID
from app.database import Base
import uuid; from datetime import datetime

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(pg_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admin_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[uuid.UUID] = mapped_column(pg_UUID(as_uuid=True))
    field: Mapped[str] = mapped_column(String(50))
    old_value: Mapped[str | None] = mapped_column(String(100))
    new_value: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

## Audit Service (admin/services/audit_service.py)

```python
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit_log import AuditLog

class AuditService:
    @staticmethod
    async def log_change(db, admin_id, entity_type, entity_id, field, old_val, new_val):
        db.add(AuditLog(admin_id=admin_id, entity_type=entity_type, entity_id=entity_id,
            field=field, old_value=old_val, new_value=new_val))
        await db.commit()
```

Wire into mutations:
```python
await AuditService.log_change(db, admin_id, "vehicle_unit", unit_id,
    "vehicleunitstatus", old_status, new_status)
```

## DB Migration (direct SQL)

```sql
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    admin_id UUID NOT NULL REFERENCES users(id),
    entity_type VARCHAR(50) NOT NULL, entity_id UUID NOT NULL,
    field VARCHAR(50) NOT NULL, old_value VARCHAR(100), new_value VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
CREATE INDEX idx_audit_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX idx_audit_admin ON audit_logs(admin_id);
```

## Error Handler Logging

Add `logger.error()` in `admin_error_handler.py` before returning JSON.

## Router Logging

Add `logger.info("admin.login.success", admin_id=str(user.id))` at auth/mutation endpoints.

## Backport to Customer App

Copy `struct_logger.py` to `app/utils/`, wire request middleware with `customer_id`.

## Verification

```bash
docker logs mvp_output-admin-api-1 --tail=5 | python3 -m json.tool  # should parse
docker logs mvp_output-admin-api-1 --tail=20 | grep "first_name" | grep -v REDACTED  # should be empty
```

## Persistent File Logging (docker logs is a ring buffer — lost on restart)

`docker logs` is a ring buffer that discards data on container recreation. For persistent troubleshooting:

**Step 1 — Create `uvicorn_logging.json` (use skill template `templates/uvicorn_logging.json`):**
- `RotatingFileHandler` for `/app/logs/admin.log` (10MB, 5 rotations)
- `RotatingFileHandler` for `/app/logs/admin-error.log` (5MB, 3 rotations, ERROR level only)
- `StreamHandler` to stdout for `docker logs` compatibility
- `propagate: false` on `uvicorn.error` and `uvicorn.access` to prevent triple-duplication

**Step 2 — Dockerfile: create log dir + pass `--log-config`:**
```dockerfile
RUN mkdir -p /app/logs
CMD ["uvicorn", "app.admin.main:app", "--host", "0.0.0.0", "--port", "8020", "--log-config", "app/admin/uvicorn_logging.json"]
```

**Step 3 — docker-compose: mount a named volume:**
```yaml
volumes:
  admin_logs:/app/logs
```
At the top of the file, declare the volume: `admin_logs:`

**Step 4 — structlog stays as `PrintLoggerFactory()`**: It writes to stdout, which uvicorn captures and routes through the file handlers. Do NOT switch to `stdlib.LoggerFactory()` — it conflicts with the uvicorn log config.

**Verification:**
```bash
# Trigger some traffic
curl -s http://localhost:8020/api/admin/health > /dev/null
sleep 1
# Check files exist and have content
docker exec mvp_output-admin-api-1 ls -la /app/logs/
docker exec mvp_output-admin-api-1 tail -5 /app/logs/admin.log
```

**Read logs from host:**
```bash
# Find the volume mount path
docker volume inspect mvp_output_admin_logs --format '{{.Mountpoint}}'
# Read directly
cat $(docker volume inspect mvp_output_admin_logs --format '{{.Mountpoint}}')/_data/admin.log
```