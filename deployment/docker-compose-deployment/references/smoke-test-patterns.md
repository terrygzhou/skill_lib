---
name: smoke-test-patterns
description: End-to-end smoke test patterns for Dockerized FastAPI apps
---

# Smoke Test Patterns

## Session Context
GloryEV CustomerApp MVP — Docker Compose stack, PostgreSQL backend, FastAPI on port 8010 (external) / 8000 (internal container).

## Test Script Structure

```python
import requests
import json
import sys

BASE = "http://mvp_output-api-1:8000/api/v1"  # INTERNAL: container name + internal port
# Use "http://localhost:8010/api/v1" for external calls

HEADERS = {}  # Auth headers added after login

def run_tests():
    results = []
    # 1. Health check
    results.append(check("health", "GET", "/health"))
    
    # 2. Auth: login to get token
    login_res = requests.post(f"{BASE}/auth/login",
        json={"email": "admin@gloryev.com", "password": "password123"})
    token = login_res.json().get("access_token")
    HEADERS["Authorization"] = f"Bearer {token}"
    
    # 3. Public endpoints
    results.append(check("vehicles", "GET", "/vehicles/", headers=None))
    
    # 4. Authenticated endpoints
    results.append(check("profile", "GET", "/membership/profile", headers=HEADERS))
    results.append(check("garage-records", "GET", "/garage/records/", headers=HEADERS))
    results.append(check("garage-bookings", "GET", "/garage/bookings/", headers=HEADERS))
    
    # Summary
    passed = sum(1 for r in results if r["status"] == "PASS")
    print(f"Results: {passed}/{len(results)} passed")
```

## Key Patterns

### Internal vs External URLs
- **Inside container:** `http://mvp_output-api-1:8000/api/v1` (Docker network name + internal port)
- **External (host):** `http://localhost:8010/api/v1` (host-mapped port)

### Robust Error Handling
```python
def check(name, method, path, headers=None):
    url = f"{BASE}{path}"
    res = requests.request(method, url, headers=headers)
    if res.status_code == 200:
        return {"name": name, "status": "PASS", "code": 200}
    # Handle non-JSON error responses gracefully
    try:
        detail = res.json().get("detail", str(res.text[:200]))
    except (json.JSONDecodeError, ValueError):
        detail = res.text[:200]
    return {"name": name, "status": "FAIL", "code": res.status_code, "detail": detail}
```

### Auth Token Lifecycle
- Login first, store token
- Reuse token for all authenticated endpoints
- If token expires mid-test, re-login

## Endpoint Verification Checklist

| Endpoint | Expected Status | Auth Required |
|---|---|---|
| `/health` | 200 | No |
| `/vehicles/` | 200 | No |
| `/auth/login` | 200 | No |
| `/membership/profile` | 200 | Yes (Bearer token) |
| `/garage/records/` | 200 | Yes |
| `/garage/bookings/` | 200 | Yes |

## Common Failures & Fixes

### 500 on authenticated endpoints
- **Cause:** Pydantic serialization error — service returns raw ORM objects
- **Fix:** Convert ORM objects to dicts in service methods (see `fastapi-jinja2-feature-build` skill)

### 404 on expected endpoints
- **Cause:** Wrong URL path — script calls `/service-records/` instead of `/garage/records/`
- **Fix:** Read router source code to discover actual `prefix` + endpoint paths

### Connection refused inside container
- **Cause:** Script uses `localhost:8010` from inside the container
- **Fix:** Use `mvp_output-api-1:8000` (container name + internal port)

### Non-JSON 500 response
- **Cause:** API returns HTML error page instead of JSON
- **Fix:** Wrap `res.json()` in try/except to handle both JSON and HTML responses

## Deployment Test Credentials

| Role | Email | Password |
|---|---|---|
| Admin | `admin@gloryev.com` | `password123` |
| Terry | `terry.zhou@example.com` | `password123` |
| Julia | `julia.zhou@example.com` | `password123` |
