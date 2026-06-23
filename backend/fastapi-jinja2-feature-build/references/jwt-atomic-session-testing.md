# JWT Atomic Session Testing

## Problem
JWT access tokens have short TTLs (5-15 min). When testing APIs via `curl`, a token obtained from login may expire before the next API call.

## Session: GloryEV CustomerApp (2026-06-06)
```bash
# Login returns token
curl -s http://localhost:8010/api/v1/auth/login -H 'Content-Type: application/json' -d '{"email": "...", "password": "..."}'

# Seconds later, the token expires
curl -s -X POST http://localhost:8010/api/v1/membership/join \
  -H "Authorization: Bearer <token>" \
  # → {"detail": "Invalid or expired token"}
```

## Fix: Atomic Session via Python `requests`
```python
import requests, json

login = requests.post(
    "http://localhost:8010/api/v1/auth/login",
    json={"email": "admin@gloryev.com", "password": "admin123"}
)
token = login.json()["access_token"]

resp = requests.post(
    "http://localhost:8010/api/v1/membership/join",
    headers={"Authorization": f"Bearer {token}"},
    json={...}
)
print(json.dumps(resp.json(), indent=2))
```

## Key Insight
- Use a single Python session to chain login + API call
- Avoids token expiry between separate shell commands
- Write the script to a `.py` file (avoids `python3 -c` shell quoting issues)

## Alternative
- Use `requests.Session()` for cookie/token persistence across calls
- Or increase JWT TTL in development config (not ideal for production parity)