# Glory EV Customer App — Deployment Audit

## Session: 2026-06-06

### Stack Components
- **App:** FastAPI + Jinja2 (SSR) on port 8010
- **Database:** PostgreSQL 16 (`gloryev_uat` database)
- **Cache:** Redis
- **Vector DB:** Qdrant (port 6333)
- **Reverse Proxy:** Nginx (orphaned container, port 80)

### DB Schema
12 tables created: `vehicles`, `users`, `orders`, `bookings`, `configurations`, `payments`, `payment_methods`, `notifications`, `documents`, `sessions`, `audit_logs`, `ai_prompts`

### Seed Data
- 5 vehicles (BYD Atto 3, BYD Seal, Tesla Model 3, Tesla Model Y, Xiaomi SU7)
- 5 users, 16 orders, 5 bookings, 5 configurations

### Issues Found
1. **Trailing-slash redirect:** `GET /api/v1/vehicles` → 307 redirect to `/api/v1/vehicles/`
2. **DB name mismatch:** `.env` references `gloryev`, but compose creates `gloryev_uat`
3. **Orphan nginx:** `mvp_output-nginx-1` container from previous compose (current compose has no nginx service)
4. **Azure services unprovisioned:** Empty `AZURE_*` connection strings in `.env.uat`
5. **Stripe keys:** Placeholder values, not production-ready
6. **JWT secret:** Present in `.env.uat` but default `.env` has masked value

### Resolution Status
- Stack is **functional** — all containers running, API healthy, data seeded
- Azure and Stripe gaps are expected for UAT/dev environment
- Trailing-slash is a client-side gotcha — clients must follow redirects or use trailing-slash URLs
