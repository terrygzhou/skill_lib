# Mock Auth Service — JWT Token Truncation Debugging

## Context

Session: 2026-06-09. Building a mock JWT auth service (`mock_auth_service.py`) to replace the original `auth_service` for MVP/demo use.

## The Bug

Symptom: Authenticated endpoints returned **401 Unauthorized** with `"Invalid or expired token"`, even though the login endpoint successfully returned valid 209-char JWT tokens.

## Debugging Path

### Step 1: Verify JWT decoding works in isolation

```bash
# Inside container — token decodes fine
docker compose exec api python -c "
from app.config import get_settings
from app.utils.auth import decode_token, generate_access_token
s = get_settings()
token = generate_access_token('user-id', s)
payload = decode_token(token, s)  # → OK, decoded successfully
"
```

### Step 2: Add debug logging to `get_auth_data`

```python
except Exception as exc:
    sys.stderr.write(f"DEBUG get_auth_data: token_len={len(token)} token={token[:40]}... error={exc}\n")
    sys.stderr.flush()
```

### Step 3: Server logs reveal the root cause

```
DEBUG get_auth_data: token_len=3 token=***... error=DecodeError: Not enough segments
```

**`token_len=3`** — the token arriving at the server is only 3 characters (`***`).

### Step 4: Root cause identified

The test script used a **literal string** `'Bearer ***'` instead of interpolating the actual token:

```python
# WRONG — literal '***' (3 chars)
auth_header = {'Authorization': 'Bearer ***'}

# CORRECT — interpolate the actual token
auth_header = {'Authorization': 'Bearer ' + token}
```

## Key Learning

### JWT Token Truncation: `'Bearer ***'` vs `'Bearer ' + token`

When testing JWT-protected endpoints, the **Authorization header must contain the full token**. A common mistake is using a literal placeholder string (`'Bearer ***'`) that only has 3 characters. The JWT decoder expects 3 `.`-separated segments (header.payload.signature), but receives only `***` → `DecodeError: Not enough segments`.

**Rule:** Always concatenate the actual token into the Authorization header:
```python
auth_header = {'Authorization': 'Bearer ' + token}
```

**Verify:** `len(auth_header['Authorization'])` should be `216` (7 for "Bearer " + 209 for the token).

### JWT Secret Key Alignment

The mock auth service and the `decode_token` function must use the **same secret key**. Misalignment between `settings.auth_secret_key` and `settings.jwt_secret_key` causes `DecodeError: KeyError`.

**Fix:** Ensure both generation (`generate_access_token`) and validation (`decode_token`) reference `settings.jwt_secret_key`.

### Mock Auth Service Pattern

For demo/MVP environments, a self-contained mock auth service eliminates external dependencies (Redis, SMS, email). Key design principles:

1. **In-memory stores** — OTP codes and refresh tokens stored in Python dicts
2. **JWT generation** — uses `jwt.encode()` with `HS256` algorithm
3. **Clean interface** — same method signatures as the original `auth_service` for drop-in replacement
4. **Login returns `demo_otp`** — the OTP code is included in the response for manual verification during demos

## Related Files

- `app/services/mock_auth_service.py` — Mock JWT auth service
- `app/utils/mock_otp_store.py` — In-memory OTP/refresh token store
- `app/routers/auth.py` — Updated to use `mock_auth_service`
- `app/dependencies.py` — JWT validation (`get_auth_data`)
- `app/config.py` — `jwt_secret_key`, `jwt_algorithm`, `jwt_access_token_expire_minutes`, `jwt_refresh_token_expire_days`
- `.env.uat` — JWT configuration (`JWT_SECRET_KEY`, `JWT_ALGORITHM`, etc.)
