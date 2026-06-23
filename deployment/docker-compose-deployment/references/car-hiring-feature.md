# Car Hiring Feature — DB Setup & UX Patterns

## DB Table Creation (no Alembic)

**Problem:** `hiring_plans` and `hirings` tables missing, causing `UndefinedTableError` on API endpoints.

**Solution:** Standalone Python script with `get_settings()` pattern:
```python
from sqlalchemy import text
from app.config import get_settings
from sqlalchemy.ext.asyncio import create_async_engine

async def create_tables():
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        # Create tables
        await conn.execute(text("CREATE TABLE IF NOT EXISTS ..."))
        # Seed data
        await conn.execute(text("INSERT INTO ... ON CONFLICT DO NOTHING"))
```

**Deploy:** `docker cp script.py container:/app/scripts/` → `docker exec container python3 /app/scripts/script.py`

### UUID Format Requirement

PostgreSQL rejects non-UUID strings for `id UUID` columns:
```
# FAILS — hyphenated string not valid UUID
'plan-trial' → InvalidTextRepresentationError

# WORKS — valid v4 hex pattern
'a1000000-0000-0000-0000-000000000001'
```

**Rule:** Use `gen_random_uuid()` for seeding, or deterministic hex patterns (`a1000000-0000-0000-0000-0000000000XX`).

## Settings Import Pattern

```python
# WRONG — Settings is a class, not an instance
from app.config import Settings
engine = create_async_engine(Settings.DATABASE_URL)  # AttributeError

# CORRECT — get_settings() is the cached singleton factory
from app.config import get_settings
settings = get_settings()
engine = create_async_engine(settings.database_url)
```

## Progress Stepper UX

**List → Progress:** Converted "How It Works" from grid cards to horizontal progress stepper.

**HTML structure:**
```html
<div class="progress-steps">
    <div class="progress-step">
        <div class="step-badge">1</div>
        <h3>Browse</h3>
        <p>Choose from our fleet</p>
    </div>
    <div class="progress-connector"></div>
    <div class="progress-step">
        <div class="step-badge">2</div>
        <h3>Apply</h3>
        <p>Complete the application</p>
    </div>
    <!-- More steps... -->
</div>
```

**CSS key patterns:**
- `progress-steps`: flex row with centered steps
- `progress-connector`: horizontal line between steps (`width: 60px; height: 3px; background: linear-gradient(90deg, var(--primary), #c8c8c8)`)
- `step-badge`: 48px circle with number
- Mobile: stack vertically, connector becomes vertical

## Template Routing

**main.py route must match template name:**
```python
@app.get("/hire/{hiring_id}", response_class=HTMLResponse)
async def hire_detail_page(request: Request, hiring_id: str):
    return templates.TemplateResponse(
        request=request, name="hire_detail.html",  # ← MUST match file
        context={"request": request, "hiring_id": hiring_id},
    )
```

**Pitfall:** Using `name="vehicle_detail.html"` for `/hire/{id}` causes template rendering mismatch — all vehicle images fail to display.

## Plan Card Display

API returns paginated plans, template must iterate `data.items`:
```javascript
const resp = await fetch('/api/v1/hire/plans/');
const plans = await resp.json();
grid.innerHTML = plans.map(p => `
    <div class="plan-card" onclick="selectPlan('${p.id}')">
        <h3>${p.name}</h3>
        <p class="plan-type">${p.description}</p>
        <p class="plan-price">$${p.weekly_rate}/wk</p>
        ...
    </div>
`).join('');
```

**Styling:** `.plan-card.selected` highlights with `border-color: var(--primary)` and green checkmark badge.
