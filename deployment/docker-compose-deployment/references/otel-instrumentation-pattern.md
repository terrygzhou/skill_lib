# OpenTelemetry Instrumentation Pattern

## Graceful Startup (No Crash When OTel Not Configured)

When wiring OTel into a Dockerized FastAPI app, the startup MUST not crash if OTel endpoints are misconfigured or unavailable.

### Pattern — conditional instrumentation

```python
# app/utils/otel.py
import os
import logging
from contextlib import contextmanager
from contextvars import ContextVar

logger = logging.getLogger(__name__)
_span_ctx: ContextVar[object | None] = ContextVar("_span_ctx", default=None)

# Lazy module — only import if OTel is enabled
OTEL_ENABLED = os.getenv("OTEL_ENABLED", "false").lower() == "true"

if OTEL_ENABLED:
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.propagate import set_global_textmap
        from opentelemetry.propagators.b3 import B3MultiPropagator

        endpoint = os.getenv("OTEL_ENDPOINT", "http://otel:4317")
        service_name = os.getenv("OTEL_SERVICE_NAME", "gloryev")

        provider = TracerProvider()
        processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
        provider.add_span_processor(processor)
        trace.set_tracer_provider(provider)
        set_global_textmap(B3MultiPropagator())
        tracer = trace.get_tracer(service_name)

        def instrument_app(app):
            FastAPIInstrumentor.instrument_app(app)
    except ImportError as e:
        logger.warning("OTel requested but SDK missing: %s — running without tracing", e)
        tracer = None
    except Exception as e:
        logger.warning("OTel init failed: %s — running without tracing", e)
        tracer = None
else:
    tracer = None

# No-op span context manager — safe when OTel disabled
@contextmanager
def span(name, **attrs):
    if tracer is None:
        yield None
        return
    with tracer.start_as_current_span(name, attributes=attrs) as s:
        _span_ctx.set(s)
        yield s

def get_current_span():
    return _span_ctx.get()

def span_attribute(key, value):
    span = get_current_span()
    if span:
        span.set_attribute(key, value)
```

### Key properties
- **No crash on missing SDK:** `ImportError` is caught, logging warns, app continues
- **No crash on bad endpoint:** Connection failures during init are caught, app continues
- **No-op span() context manager:** Safe to call even when OTel is disabled
- **Env-driven:** `OTEL_ENABLED=false` (default) means zero overhead

### Environment variables (add to `.env`)
```
OTEL_ENABLED=false          # Set to "true" when OTel collector is running
OTEL_ENDPOINT=http://otel:4317  # gRPC endpoint
OTEL_SERVICE_NAME=gloryev   # Service identifier in traces
```

## Admin App Re-export Pattern

When you have separate admin and customer apps sharing OTel config:

```python
# app/admin/utils/otel.py — re-export from shared
from app.utils.otel import *  # noqa: F401,F403
```

This lets admin routers import `from ..utils.otel import instrument_app` and `span` without duplicating logic.

## Adding Manual Spans to Service Methods

### Pattern — `with span()` around key operations

```python
from app.utils.otel import span, span_attribute

class AuthService:
    @staticmethod
    async def register_user(email: str, password: str, db: AsyncSession) -> User:
        with span("auth.register_user", attributes={"user.email": email}):
            # ... existing logic ...
            existing = await db.execute(select(User).where(User.email == email))
            if existing.scalar_one_or_none():
                raise HTTPException(status_code=409, detail="Email already registered")
            # ... rest of method ...
```

### Pitfall — automated indentation wrapping breaks syntax

**DO NOT** try to programmatically wrap multi-line async method signatures with `with span():` using `execute_code`. The indentation manipulation is fragile and consistently breaks Python syntax on:
- Multi-line function signatures (`async def foo(\n    param1: int,\n    param2: str\n) -> ReturnType:`)
- Methods with `@staticmethod` or other decorators
- Nested `from` imports inside method bodies

**Preferred approach:** Use manual `patch()` edits or add the span wrapper at a single entry point (e.g., the first executable line of the method, before any imports).

### Which services to instrument
- **Mutation services** — `update_status`, `create_*`, `delete_*` — YES, add spans
- **Read-only services** — `list_*`, `get_*` — Optional, auto-instrumentation covers HTTP
- **Admin services with no status field** — Skip audit logging entirely (e.g., Vehicle catalog)

## Docker Deployment for OTel

### When OTel collector is running alongside the app
```yaml
# docker-compose.yml
services:
  otel:
    image: otel/opentelemetry-collector:latest
    ports:
      - "4317:4317"  # gRPC
      - "4318:4318"  # HTTP
    volumes:
      - ./otel-config.yml:/etc/otel/config.yml
    command: --config /etc/otel/config.yml
```

### Verify spans are flowing
```bash
# Check collector health
curl -s http://localhost:13133/health

# Check app logs for OTel warnings
docker compose logs api | grep -i "otel\|trace\|span"
```

## Session-Specific Findings

- **Prometheus histogram label mismatch:** If middleware sets `method`/`path` labels but the histogram definition doesn't declare them, FastAPI returns 500 on every request. Fix: add `labels=["method", "path"]` to histogram definition.
- **Duplicate metric registration:** When both customer and admin middleware define the same Prometheus metrics, the second registration crashes. Fix: share metrics via import from a common `routers/metrics.py`.
