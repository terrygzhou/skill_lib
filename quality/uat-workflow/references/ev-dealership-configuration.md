# Glory EV Project Configuration

## Environment

- **Base URL:** `http://localhost:8010` (customer app), `http://localhost:8020` (admin)
- **Test credentials:** `terry.zhou@example.com` / `password123`
- **Container:** `mvp_output-api-1`
- **Service:** `api`
- **Docker rebuild:** `cd mvp_output && docker compose build --no-cache api && docker compose up -d api`
- **Health check:** `curl -s http://localhost:8010/api/v1/health`

## Seed Data

```bash
docker cp seed/scripts/seed_all.py mvp_output-api-1:/tmp/seed_all.py
docker exec mvp_output-api-1 python /tmp/seed_all.py
```
- 27 tables: 4 users, 12 vehicles, 60 images, 36 configurations, 16 vehicle units, 8 service types, 5 orders, 5 payments, 4 bookings, 3 service bookings, 6 service records, 6 invoices, 3 feedback, 2 reminders, 3 memberships, 2 rewards, 8 wishlist items, 10 FAQs, 10 support cases, 34 case messages, 2 enquiries, 4 hiring plans, 4 hirings

## Automated Runner

```bash
python uat_runner.py
```
- **Payment schema note:** Use valid enum methods (`stripe`, `bank_transfer`, `other`) — NOT `credit_card`
- **Static asset paths:** Case-sensitive filenames (e.g., `byd-atto-1.jpg` not `BYD-Vantage-01.jpg`)

## Page Checklist

| # | Page | URL | Focus Areas |
|---|------|-----|-------------|
| 1 | Homepage | `/` | Hero, featured grid, nav, text duplication |
| 2 | Explore | `/explore` | Vehicle grid, sidebar filters, search, pagination |
| 3 | Vehicle Detail | `/vehicle/{id}` | Title loads (not "Loading..."), images, specs, availability badge+count, configurator |
| 4 | Login | `/login` | Form renders, credentials work, redirects to `/dashboard` |
| 5 | Dashboard | `/dashboard` | Card counts correct, links work, membership progress, layout balance |
| 6 | Orders | `/orders` | Order cards, status badges, vehicle names shown, date format |
| 7 | Garage | `/garage` | Tabs (Bookings/Records/Feedback/Invoices/Reminders), forms, alignment |
| 8 | Customer Care | `/care` | FAQs load, tabs, enquiry form |
| 9 | Hire | `/hire` | Vehicle cards unique (no duplicates), availability, filters |
| 10 | Membership | `/membership` | Tier display, points, progress bar, benefits text spacing |
| 11 | Wishlist | `/wishlist` | Saved items, remove/add, compare feature, grid balance |
| 12 | Documents | `/documents` | Upload form, document list, empty state |

## Glory EV Specific Anti-Patterns (in addition to generic ones)

| Symptom | Fix |
|---------|-----|
| Vehicle card shows "BYD Eco BYD Eco" | Template renders `v.brand + ' ' + v.model` twice — deduplicate in `browse.html`/`index.html` |
| Availability shows "Checking availability..." forever | Two causes: (1) Inline script syntax error kills IIFE. (2) Availability API returns `{regions:[], total_units:N}` with empty regions — frontend must check `available_units` when `regions` is empty |
| Nav highlight wrong | Add `request.path` to `base.html` context, use `{% if request.path.startswith(...) %} active{% endif %}` |
| Benefit text overlap | Add `&nbsp;` or CSS `margin-right` after benefit name |
| Duplicate cards on Hire | Backend returns vehicle list instead of distinct units — check `hiring_service.py` query |
| Configurator template error | `{{ vehicle_name }}` not passed — remove or pass from route |
| Form button misaligned | Make "Book Service" full-width or use flexbox column equalization |
| Hire plan shows "180-null days" | `max_days` is NULL for Long Term plan — `${plan.max_days ?? 'unlimited'} days` |
| Hire vehicles returns 500 without auth | `GET /api/v1/hire/vehicles` returns 401 — frontend must login first or redirect to signin |

## Admin Sub-App Testing

- **Login route must exist:** `@app.get("/login")` serving `login.html` — without it, `/admin/login` returns 404
- **Bootstrap CSS** must load from CDN (`https://cdn.jsdelivr.net/...`) not from `{{ base_path }}/npm/...`

## FastAPI + Jinja2 SSR Pitfalls

- **Password min_length=8:** Default test password `pass123` (7 chars) is rejected. Use `password123`.
- **Router not mounted = silent 404:** Check `main.py` for `include_router(...)`.
- **Cross-app endpoint separation:** Endpoints in `admin/main.py` (port 8020) are NOT accessible on customer app (port 8010).
- **SPA routes:** Configure & Order uses `configureVehicle()` JS call, not `/vehicle/<id>/configure` (404)
- **Auth redirect:** `/membership`, `/bookings`, `/orders`, `/dashboard` redirect to `/signin`; `/garage`, `/care` show page unauthenticated
