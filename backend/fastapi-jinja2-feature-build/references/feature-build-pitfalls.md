# Feature Build Pitfalls & Patterns

## CSS
- `background:` shorthand overrides inline `background-image`. Use `background-color` to preserve dynamically-set background images via `el.style.backgroundImage = 'url(...)'`.
- When CSS `background-image` shows in computed styles but renders blank, check for shorthand overrides or `background-size` missing.

## Database
- asyncpg UUID parameter casting: use `CAST(:uid AS uuid)` NOT `:id::uuid` in raw SQL strings. The latter fails with syntax errors.
- Multi-column unique constraints on new tables require explicit type creation for enums (e.g., `hiringstatus`, `pickuppreference`).
- New DB columns: write a Python script, `docker cp` into container, run via `docker exec`. Verify with a query after execution.
- Schema additions to existing models require `docker compose up -d --build api` to update SQLAlchemy ORM.

## Relationships
- Bidirectional `relationship()` must use consistent `back_populates` names on BOTH sides. If one side says `back_populates="customer"`, the other must match exactly. Adding the relationship on only one model file causes `Mapper has no property` errors.
- When adding new relationships to existing models, use `foreign_keys=` to disambiguate if multiple FKs exist.
- Customer ↔ VehicleUnit: `foreign_keys="VehicleUnit.customer_id"` links ownership by plate_num.

## Payment & Hiring Flows
- For multi-phase flows (submit → payment → completion): return a payment ID from creation, redirect to `/payment/{id}`, then auto-redirect to `/` on completion.
- **User preference**: payment completion redirects to home page (`/`), NOT to confirmation/orders pages.
- Dashboard count cards: fetch multiple APIs in parallel with `Promise.all()`, then update DOM. Handle 4xx gracefully (e.g., membership not enrolled).
- Hiring pricing: always calculate `duration_weeks` first, then apply membership discount to weekly rate. Store both discounted and undiscounted rates for audit.

## Deployment
- `docker compose up -d --build api` is required for model changes; static file changes take effect immediately.
- DB column additions use raw SQL scripts `docker cp`'d into the container. Always verify with a query after execution.
- Templates in Jinja2 require no rebuild — change and refresh browser.

## Australian Vehicle Plates
- VIC format: `ABC 123` (3 letters + space + 3 digits)
- BYO customer vehicles: `BYO ###` convention
- Fleet vehicles: branded prefix like `GLR ###`
- `in_production`/`in_transit` units have no plates yet
- `plate_num` is nullable VARCHAR(20), unique constraint
- Hireable statuses: `delivered`, `used`, `returned` (NOT `allocated` — those are sold to customers)
