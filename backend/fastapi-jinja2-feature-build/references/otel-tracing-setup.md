# OpenTelemetry Tracing in FastAPI + Docker UAT

## Dependencies
Add to `requirements.txt`:
```
opentelemetry-api
opentelemetry-sdk
opentelemetry-instrumentation-fastapi
```

## Instrumentation Setup (`app/utils/otel.py`)
```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

# Use in-memory exporter (safe when no Jaeger/collector is available)
provider = TracerProvider()
processor = BatchSpanProcessor(InMemorySpanExporter())
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

def instrument_app(app):
    FastAPIInstrumentor.instrument_app(app)
```

## Wiring in `main.py`
```python
# Wrap in try/except — fails gracefully if collector unavailable
try:
    from app.utils.otel import instrument_app
    instrument_app(app)
except Exception:
    pass  # Skip if OTEL collector unavailable
```

## Admin App (separate FastAPI instance)
Same pattern in `app/admin/main.py`, but import uses relative path:
```python
from ..utils.otel import instrument_app
```

## Nginx/UAT Notes
- When no Jaeger collector is deployed, use `InMemorySpanExporter` to avoid connection-refused noise in logs
- When Jaeger IS deployed, replace with `OTLPSpanExporter(endpoint="http://jaeger:14250")`
- OTel middleware adds significant overhead — profile before enabling in production

## Admin Sub-App Import Pitfall
When disabling OTel in admin `main.py`, the import line may include extra symbols:
```python
# ❌ Bad — imports FastAPI internals from otel module
from ..utils.otel import instrument_app, HTTPException, Request
# ✅ Correct — only import what otel.py actually exports
from ..utils.otel import instrument_app
```
Always verify `otel.py` exports before importing. If commenting out the import, comment the ENTIRE line including all imported names.

## Structlog Event Arg (Middleware)
Structlog loggers require an event string as first positional arg. In request logging middleware:
```python
log_fn(f"{method} {path}", request_id=rid, duration_ms=duration)
```
