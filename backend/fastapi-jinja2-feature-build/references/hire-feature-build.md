# Hire Feature Build — Lessons (2026-06-12)

## Issues & Fixes

### Network Error on `/hire/{unit_id}`
- **Cause**: `main.py` route `/hire/{hiring_id}` rendered `vehicle_detail.html` instead of `hire_detail.html`
- **Fix**: Updated `TemplateResponse(name="hire_detail.html")` in main.py

### Blank "Select Plan" section
- **Cause**: `hiring_plans` table didn't exist in PostgreSQL; API returned 500
- **Fix**: Created table + seeded 4 plans + created `hiringstatus`/`pickuppreference` enum types

### Application submission fails — "Customer not linked"
- **Cause**: Authenticated user had no linked customer record
- **Fix**: Created customer record, linked to user via `customer_id` FK

### Pydantic validation error — `date_from_datetime_inexact`
- **Cause**: Schema declared `created_at: date` but ORM returns `datetime` for `TIMESTAMPTZ`
- **Fix**: Changed to `created_at: datetime` in Pydantic schema

### CSS `background` shorthand overrides inline `background-image`
- **Cause**: `.vehicle-img { background: var(--bg-secondary); }` uses the shorthand `background` property, which resets ALL background sub-properties including `background-image`. This means inline styles setting `background-image: url(...)` get wiped out.
- **Fix**: Use `background-color: var(--bg-secondary)` instead of `background:` when you need to preserve `background-image` or `background-size`. The `background` shorthand sets `background-image: none` by default.
- **Rule**: Never use `background:` shorthand on elements that might receive `background-image` via inline styles or JS. Use `background-color:` for color-only fallbacks.

### Vehicle image thumbnails missing
- **Cause**: Vehicle records in DB have `image_url = NULL` despite static images existing in `/app/static/vehicles/`
- **Fix**: Create a script to map model names → image paths and update `vehicles.image_url`
- **Pattern**: Use `UPDATE vehicles SET image_url = :img WHERE model = :model` for each model-image mapping
- **Script**: `scripts/update_vehicle_images.py` — syncs static asset paths to DB records

## Database Setup for New ORM Tables
```sql
-- 1. Create enums FIRST
CREATE TYPE hiringstatus AS ENUM ('pending', 'under_review', 'approved', 'paid', 'active', 'returned', 'completed', 'cancelled', 'declined');
CREATE TYPE pickuppreference AS ENUM ('morning', 'afternoon');

-- 2. Create tables referencing enums
CREATE TABLE hiring_plans (...);
CREATE TABLE hirings (...);

-- 3. Seed data
INSERT INTO hiring_plans ... ON CONFLICT DO NOTHING;
```

## Frontend Form Submission Pattern
```javascript
const submitHireForm = async (e) => {
    e.preventDefault();
    const token = localStorage.getItem('access_token');
    if (!token) {
        alert('Please sign in to submit a hire application.');
        window.location.href = '/login';
        return;
    }
    const payload = { /* form fields */ };
    const resp = await fetch('/api/v1/hire/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(payload)
    });
    const result = await resp.json();
    if (resp.ok) {
        alert(`Application submitted! Reference: ${result.hiring_number}`);
    }
};
```

## Docker Commands
```bash
# Rebuild container
docker compose up -d --build api

# Copy script to container
docker cp scripts/create_hiring_tables.py mvp_output-api-1:/app/scripts/

# Run script in container
docker exec mvp_output-api-1 python3 /app/scripts/create_hiring_tables.py

# Verify tables
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev_uat -c "\dt *hiring*"
```

## carbar.com.au Reference Patterns
- Progress stepper for multi-step flows (Browse → Plan → Details → Payment → Confirm)
- Plan cards showing: name, price/week, duration range, excess, upfront fee
- Inline application form on same page as plan selection
- T&C acceptance checkbox before submit
- Real-time pricing updates when dates change
