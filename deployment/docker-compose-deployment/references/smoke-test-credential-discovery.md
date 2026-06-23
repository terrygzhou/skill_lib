# Smoke Test Credential Discovery

**Session:** June 8, 2026 — GloryEV CustomerApp smoke tests

## Problem

Smoke tests fail because the test script uses credentials (`terry.zhou@example.com` / some password) that don't match the actual seeded users in the database.

## Root Cause

The smoke test script hardcodes test credentials, but the seed script (`seed_all.py`) creates different users with different passwords. The mismatch causes 401/403 authentication failures on protected endpoints.

## Fix

1. **Discover seeded credentials:** Search `seed_all.py` for `email` and `password` strings:
   ```bash
   grep -n 'password\|email' seed_all.py
   ```
   Found: `admin@gloryev.com` with password `password123`.

2. **Update smoke test script:** Replace hardcoded credentials:
   ```python
   # OLD
   login_data = {"email": "terry.zhou@example.com", "password": "some_old_password"}
   # NEW
   login_data = {"email": "admin@gloryev.com", "password": "password123"}
   ```

3. **Copy updated script to container and re-run:**
   ```bash
   docker compose cp smoke_test.py mvp_output-api-1:/app/smoke_test.py
   docker compose exec mvp_output-api-1 python3 /app/smoke_test.py
   ```

## Rule

**Always discover test credentials from the seed script** before writing smoke tests. The seed script (`seed_all.py`, `seed_byd.py`, etc.) is the source of truth for user accounts, passwords, and test data. Never assume or hardcode credentials — read them from the seed script.

## Verification

After updating credentials, verify the login endpoint returns a token:
```bash
curl -s -X POST http://localhost:8010/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@gloryev.com", "password": "password123"}' | jq -r '.access_token'
```

## Related

- `references/gloryev-seed-injection.md` — seed script patterns
- `references/smoke-test-patterns.md` — smoke test framework
