# Membership Feature — Build Walkthrough

## Architecture

Glory EV Customer App uses FastAPI + Jinja2 SSR. Membership feature implements a 5-tier loyalty programme (Bronze → Silver → Gold → Platinum → Diamond).

## Files Created/Modified

### Backend
- `app/models/membership.py` — SQLAlchemy model (already existed)
- `app/models/membership_reward.py` — Reward model (already existed)
- `app/schemas/membership.py` — Pydantic schemas: `MembershipResponse`, `MembershipRules`, `MembershipRewardResponse` (already existed)
- `app/services/membership_service.py` — `get_or_create_membership`, `add_points`, `redeem_points` (PATCHED: replaced `get_membership` with `get_or_create_membership` in 3 locations)
- `app/routers/membership.py` — PATCHED: `/profile` endpoint uses `get_or_create_membership`

### Frontend
- `app/templates/membership.html` — NEW: full membership UI template
- `app/templates/base.html` — PATCHED: added "Membership" nav link
- `app/static/css/style.css` — APPENDED: 326 lines of membership CSS
- `app/main.py` — PATCHED: added `@app.get("/membership")` web route

### Database
- Seeded membership records for all 5 users via direct SQL `INSERT`. Required columns: `id`, `user_id`, `tier`, `points_balance`, `points_earned`, `points_redeemed`, `tier_since`, `status`, `created_at`, `updated_at`. Used `ON CONFLICT (user_id) DO NOTHING` for idempotency.

## API Endpoints

| Endpoint | Auth | Description |
|---|---|---|
| `GET /api/v1/membership/profile` | Bearer token | Get/create membership for current user |
| `GET /api/v1/membership/rules` | None | Get point-earning rules |
| `GET /api/v1/membership/rewards` | Bearer token | List user's redeemed rewards |
| `POST /api/v1/membership/points` | Bearer token | Add points (purchase, test drive, etc.) |
| `POST /api/v1/membership/redeem` | Bearer token | Redeem points for a reward |

## Membership Tiers & Thresholds

| Tier | Points Needed | Benefits |
|---|---|---|
| Bronze | 0 | Welcome Perks, Birthday Bonus |
| Silver | 500 | Priority Booking, Exclusive Offers |
| Gold | 1,500 | Free Service, Extended Warranty |
| Platinum | 5,000 | Roadside Assist, VIP Lounge |
| Diamond | 15,000 | Bespoke Purchase, Dedicated Concierge |

## Key Fix

**Router bug:** `get_membership` raised 404 when no record existed. Fixed by switching to `get_or_create_membership` which auto-enrolls users at Bronze tier. Same fix applied to `add_points` and `redeem_points` in the service layer.

## Deployment Notes

- App runs on port 8010; Nginx proxy on port 80
- DB: `gloryev_uat` on PostgreSQL
- After code changes: `docker compose up -d --build api`
- Membership tables were auto-created by SQLAlchemy, NOT in Alembic migrations. Alembic sync is pending.

## Verification

- All API endpoints tested and returning correct data
- Browser verified: login → membership page renders all sections (status, progress, rules, tiers, rewards, redeem form)
- 5/5 users seeded with Bronze membership records