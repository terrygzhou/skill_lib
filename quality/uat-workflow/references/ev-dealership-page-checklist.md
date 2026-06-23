# GloryEV Customer App — UAT Page Checklist

## Test Accounts
- Seeded: `terry.zhou@example.com` / `password123`
- Verify authenticated state: "Hello, Terry" greeting appears after login

## Page Coverage (systematic order)

| # | Page | URL | Auth | What to Verify |
|---|------|-----|------|----------------|
| 1 | Home | `/` | No | Nav, hero, featured models, benefits |
| 2 | Browse | `/browse` | No | Vehicle grid, filters (brand/region/price/drivetrain/body type/range), search |
| 3 | Vehicle Detail | `/vehicle/{id}` | No | Specs, image gallery, configurator, Book Test Drive, Configure buttons, pricing |
| 4 | Sign In | `/signin` | No | Email/password login, verification code tab, sign up link |
| 5 | Dashboard | `/dashboard` | Yes | Card counts (orders, bookings, service records), quick actions, clickable cards |
| 6 | Orders | `/orders` | Yes | Order list, order cards, status badges, order detail |
| 7 | Profile | `/profile` | Yes | Account details, editable profile, change password, document upload, notification prefs |
| 8 | Garage | `/garage` | Yes | Vehicle units list, lifecycle status, service records |
| 9 | Bookings | `/bookings` | Yes | Test drive booking list, booking detail, confirmation |
| 10 | Customer Care | `/care` | Yes/No | Cases list, FAQs, new enquiry form |
| 11 | Membership | `/membership` | Yes | Points balance, tier, history, rewards |
| 12 | Hire | `/hire` | No | Hire plans, pricing, availability, booking flow |
| 13 | Finance | `/finance` | No/Yes | Finance calculator (buy vs lease/subscription) |
| 14 | Wishlist | `/wishlist` | Yes | Wishlist items, add/remove |
| 15 | Documents | `/documents` | Yes | Uploaded documents list, types, upload form |

## API Endpoints to Verify (auth required)

| Endpoint | Status | Notes |
|----------|--------|-------|
| `/api/v1/vehicles/` | List | Should return 200 |
| `/api/v1/vehicles/{id}` | Detail | Single vehicle — often 500s on schema mismatch |
| `/api/v1/orders/` | List | Should return 200 |
| `/api/v1/orders/{id}` | Detail | Single order — often 500s on schema mismatch |
| `/api/v1/customers/me` | Profile | Customer details |
| `/api/v1/bookings/` | List | Test drive bookings |
| `/api/v1/garage/units` | List | My garage vehicles |
| `/api/v1/garage/service-types` | List | Available service types |
| `/api/v1/garage/service-bookings` | List | Service bookings |
| `/api/v1/garage/service-records` | List | Service history |
| `/api/v1/membership/` | Profile | Points, tier |
| `/api/v1/cart/` | List | Cart contents |
| `/api/v1/notifications/` | List | Notifications |
| `/api/v1/notifications/preferences` | Settings | Notification prefs |
| `/api/v1/care/cases` | List | Support cases |
| `/api/v1/care/faq` | List | FAQs |
| `/api/v1/wishlist/` | List | Wishlist items |
| `/api/v1/finance/` | Calculator | Finance calculator |
| `/api/v1/dashboard/stats` | Stats | Dashboard aggregation |

## Common GloryEV UAT Patterns

1. **List vs Detail endpoint divergence:** List endpoints (`/vehicles/`) work but detail endpoints (`/vehicles/1`) 500 due to schema serialization on nested objects. Always test both.
2. **SPA "Loading..." hang:** When JS fetch fails (500/404), inline scripts often have no error handler — page stays on "Loading..." indefinitely. Check console for the failed request.
3. **Router prefix mismatch:** `finance_router.router` prefix may not match template's hardcoded paths. Check `finance.py` route definitions.
4. **Enum display issues:** Drivetrain (`rwd` vs `RWD`), body type, status — enums often not uppercased in templates.
5. **Authenticated nav redirect:** Some pages redirect to `/signin` if unauthenticated; others show empty state. Verify which behavior is intended.

## Report Template

```markdown
## 018 — UAT Findings (DATE)

Browser UAT identified issues across all pages. Tested: [list pages].

| ID | Priority | Page | Summary | Details |
|----|----------|------|---------|---------|
| 018-B1 | P1 | Page | One-line symptom | API response code, root cause hypothesis |
```
