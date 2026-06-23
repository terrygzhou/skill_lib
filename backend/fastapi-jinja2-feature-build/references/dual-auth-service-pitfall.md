# Dual Auth Service Pitfall

## Problem

The GloryEV project has TWO implementations of the auth service:
- `app/services/auth_service.py` — "proper" service with `AuthService` class
- `app/utils/mock_auth.py` — "mock" service with `MockAuthService` class

**Both implement the same methods:** `register_user`, `login_with_password`, `get_user_profile`, `change_password`, `send_otp`, `verify_otp`, `refresh_tokens`.

The routers import and use `mock_auth_service`:
```python
from app.utils import mock_auth_service
# ...
return await mock_auth_service.get_user_profile(user_id, db)
```

## Pitfall

If you fix a bug or add a feature in `auth_service.py` but forget `mock_auth.py`, **the change will have zero effect at runtime**. The router never calls `auth_service`.

## Fix Pattern

When modifying auth behavior, apply changes to BOTH files:

1. Edit `mock_auth.py` — this is what the router actually uses
2. Edit `auth_service.py` — for consistency and if it's ever wired in
3. Rebuild: `docker compose build api && docker compose up -d --force-recreate api`

## Diagnosing

Check which service the router actually imports:
```bash
grep "from app.*auth" mvp_output/app/routers/auth.py
# Returns: from app.utils import mock_auth_service
```

## Session Example

When simplifying `users` table and removing profile fields, the initial fix was applied to `auth_service.py` only. After rebuilding, `/auth/me` still returned `null` for customer fields because the router was calling `mock_auth_service.get_user_profile()` which still had the old single-table logic. Fix required patching `mock_auth.py` with the same customer merge logic.
