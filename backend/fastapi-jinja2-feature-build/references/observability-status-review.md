# Observability Feature 014 — Implementation Gap Analysis

**Date:** 2026-06-15
**Author:** Session review

## Spec-to-Implementation Verification Checklist

When reviewing whether a planned feature is actually implemented, work through this checklist:

### 1. File Existence vs. Wiring
Just because a file exists doesn't mean it's used. Check:
- **Routers exist** → grep for `include_router(X_router)` in `main.py` to confirm wiring
- **Middleware defined** → grep for `app.add_middleware(...)` to confirm activation

### 2. Metrics: Defined ≠ Collected
```bash
# File exists?
ls app/admin/routers/metrics.py

# But is the middleware ACTUALLY calling the counter?
grep "http_requests_total.inc\|http_request_duration.observe" app/admin/middleware.py
# If empty → metrics endpoint returns zeroed counters (dead endpoint)
```

### 3. OpenTelemetry: Instrumented ≠ Enabled
```bash
# otel.py exists with instrument_app()?
cat app/utils/otel.py

# But is it COMMENTED OUT in main.py?
grep "instrument_app\|# from.*otel" app/main.py app/admin/main.py

# Are OTel env vars set?
grep "OTEL_" .env.uat
# If missing → console exporter won't even try
```

### 4. Audit Logging: Wired on One Service ≠ All
```bash
# audit_service.py exists?
ls app/admin/services/audit_service.py

# Which services actually call log_change()?
grep -rn "from.*audit_service import log_change" app/admin/services/*.py
# If only 1 of 5 mutation services calls it → incomplete audit trail
```

### 5. Logging: Structured ≠ PII-Redacted
```bash
# struct_logger.py exists?
ls app/utils/struct_logger.py

# Is log_filter.redact_pii in the processor chain?
grep "redact_pii\|log_filter" app/utils/struct_logger.py
```

### 6. Tests: Plan Says "Yes" ≠ Files Exist
```bash
# Do test files exist for this feature?
find tests/ -name "*observability*" -o -name "*audit*" -o -name "*metrics*"
# If nothing → testing gap
```

### 7. Docker Build: New Dependencies ≠ Container Has Them
```bash
# requirements.txt lists new packages?
grep "prometheus_client\|opentelemetry" requirements.txt

# But was the container actually rebuilt after adding them?
# Check by running inside container:
docker exec <container> python -c "import prometheus_client; print('OK')"
# ImportError → rebuild needed
```

## Phase Status Summary

**Last verified: 2026-06-16**

| Phase | Tasks | Status | Gap |
|-------|-------|--------|-----|
| 1. Structured Logging | T1.1–T1.4 | ✅ Done | — |
| 2. Request Logging | T2.1–T2.3 | ✅ Done | — |
| 3. Error Logging | T3.1–T3.2 | ✅ Done | — |
| 4. Audit Logging | T4.1–T4.6 | ✅ Done (P1) | Read-only services correctly excluded. Mutation services (booking, order, payment, vehicle_unit, hiring) all wired. |
| 5. Prometheus | T5.1–T5.3 | ✅ Done | Both customer and admin middleware call .inc()/.observe() |
| 6. OpenTelemetry | T6.1–T6.5 | ✅ Done (P1) | instrument_app() active in both main.py files. Admin otel.py re-exports from shared. Env vars present. |
| 7. Docker | T7.1–T7.3 | ⚠️ Partial | Some `.py.new` files remain (P2) |
| 8. Testing | T8.1–T8.4 | ❌ Not started | No test files |

**Overall P1: Complete. Remaining gaps are P2 (testing, `.py.new` promotions).**

**To activate OTel at runtime:** Set `OTEL_ENABLED=true` in `.env.uat` and rebuild.

## Remaining P2 Items (not P1)
- `.py.new` file promotions (notifications, QR codes, booking feedback, reschedule)
- Admin hiring management router
- Admin customer configuration view
- Observability unit tests

## Common Anti-Patterns Observed

1. **Middleware imports metrics but never increments them** — most common cause of "dead" `/metrics` endpoints
2. **OTel instrumentation commented out** — usually because of import errors during setup; never uncommented later
3. **Audit service written but only wired to one endpoint** — easy to forget to wire into other mutation services
4. **Env vars in `.env.example` but not `.env.uat`** — feature works locally but not in UAT
