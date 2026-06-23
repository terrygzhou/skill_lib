---
title: In-Memory Mock Stores for External Dependencies
context: Docker container testing fails when Redis, SMS gateways, or email providers are unavailable. Replace them with in-memory mock stores.
---

# In-Memory Mock Stores

## Problem

Tests inside Docker containers fail when they depend on external services (Redis, SMS, email). The mock store pattern replaces these dependencies with an in-memory equivalent.

## Solution

Create `app/utils/mock_otp_store.py` — an in-memory store mirroring the Redis client interface.

### Key Principles

1. **Drop-in replacement** — identical method signatures, all `async def`
2. **TTL simulation** — `time.time()` expiration checks
3. **Demo OTP exposed** — `send_otp` returns the generated code for demo verification
4. **Zero setup** — no Redis container needed

### Migration Steps

```python
# In auth_service.py:
# Before: from app.utils.redis_client import redis_client
# After:  from app.utils.mock_otp_store import mock_otp_store
# Replace all redis_client.X() → mock_otp_store.X()
# Then: docker compose build api && docker compose restart api
```

### When to Use

- Demo/dev environments without Redis
- Unit tests independent of external services
- CI pipelines lacking Redis container
- Fast iteration where Redis setup blocks progress

### Trade-offs

| Aspect | Redis | Mock Store |
|--------|-------|------------|
| Persistence | Survives restarts | Lost on restart |
| Multi-process | Shared state | Process-local |
| Setup | Requires container | Zero setup |
