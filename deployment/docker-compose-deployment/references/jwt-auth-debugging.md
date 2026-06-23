# JWT Auth Debugging Session

## Context
Session: June 9, 2026 — Mock auth service implementation and JWT debugging for GloryEV.

## Learning: `'Bearer ***'` Token Truncation Bug

A test script sent the literal string `'Bearer ***'` (3 characters) as the Authorization header instead of interpolating the actual token. The JWT decoder expected 3 `.`-separated segments but got only `***`.

**Fix:**
```python
auth_header = {'Authorization': 'Bearer ' + token}
```

**Verify:** `len(auth_header['Authorization'])` should be ~216 (7 for "Bearer " + 209 for the token).

## Learning: Mock Auth Service for Demo Environments

For MVP/demo environments, external dependencies (Redis, SMS, email gateway) add unnecessary complexity. A self-contained mock auth service with in-memory stores provides:

1. **In-memory OTP store** — `MockOTPStore` with `_store`, `_attempts`, `_refresh_tokens` dicts
2. **JWT generation** — `jwt.encode()` with `HS256`, using `settings.jwt_secret_key`
3. **Clean interface** — drop-in replacement for `auth_service`
4. **Demo OTP** — login returns `demo_otp` in the response for manual verification

## Deployment: `docker cp` hot-deploy

For Python code changes, use `docker cp` + `docker compose restart api` instead of full rebuilds. Jinja2 templates and static assets don't need restart after `docker cp`.

**Verify deployment:**
```bash
docker exec mvp_output-api-1 grep -n 'mock_auth_service' /app/app/routers/auth.py
```

## Key Takeaways

1. **JWT header must interpolate actual token** — never hardcode `'Bearer ***'`
2. **Mock auth eliminates external deps** — no Redis, no SMS, no email gateway needed
3. **`docker cp` is faster than rebuild** — instant hot-deploy for individual file changes
4. **Jinja2 templates auto-reload** — no restart needed after `docker cp`
5. **Python code needs restart** — `docker compose restart api` after `docker cp`
6. **JWT secret alignment** — `settings.jwt_secret_key` must match between generation and validation
