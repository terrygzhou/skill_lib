# Enum Creation Pattern for PostgreSQL + SQLAlchemy

## Problem
SQLAlchemy `SAEnum` maps Python enum values to PostgreSQL types, but **does NOT auto-create the PostgreSQL ENUM type**. You must create it explicitly before any INSERT.

## Workflow

### 1. Create Enum Types (Raw DDL)
```sql
CREATE TYPE hiringstatus AS ENUM ('pending', 'under_review', 'approved', 'paid', 'active', 'returned', 'completed', 'cancelled', 'declined');
CREATE TYPE pickuppreference AS ENUM ('morning', 'afternoon');
```

### 2. ORM Model Declaration
```python
from enum import Enum
from sqlalchemy import SAEnum
from sqlalchemy.orm import Mapped, mapped_column

class HiringStatus(str, Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    # ...

class Hiring(Base):
    status: Mapped[HiringStatus] = mapped_column(
        SAEnum(HiringStatus, values_callable=lambda e: [v.value for v in e])
    )
```

### 3. Table DDL (References the Type)
```sql
CREATE TABLE hirings (
    status hiringstatus NOT NULL DEFAULT 'pending',
    -- ...
);
```

## Symptom When Missing
```
ProgrammingError: type "hiringstatus" does not exist
```

## Auth-Dependent Feature Wiring

### User → Customer Linking Pattern
The `get_customer_id` dependency extracts customer ID from JWT. Requires:
1. `users.customer_id → customers.id` FK populated
2. Customer record exists with matching `users.customer_id`
3. Registration auto-creates customer if missing

**Common error:** `Customer not linked to this user account` — means `users.customer_id` is NULL.

**Fix in seed script:**
```python
# Create customer record
customer = Customer(id=uuid, email=email, ...)
db.add(customer)
await db.flush()

# Link user to customer
user.customer_id = customer.id
```

### Form Submission via JS Fetch (JWT Auth)
```html
<script>
fetch('/api/v1/hire/', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${localStorage.getItem('access_token')}`
  },
  body: JSON.stringify({
    vehicle_unit_id: unitId,
    plan_id: planId,
    start_date: startDate,
    end_date: endDate,
    tc_accepted: true
  })
})
.then(r => r.json())
.then(data => {
  if (r.ok) {
    // Show success
  }
});
</script>
```

**Authentication flow:**
1. User logs in via `/login` → receives `access_token`
2. Token stored in `localStorage`
3. Form POST includes `Authorization: Bearer *** header
4. Backend `get_customer_id` dependency validates token and extracts customer ID

### Template Routing Pitfall
When using path params (`/hire/{hiring_id}`), ensure:
1. `main.py` routes to the correct template name
2. Template file exists with matching `{% extends "base.html" %}`
3. API routes use `/api/v1/...` prefix to avoid collision

**Common bug:** Wrong template name in `TemplateResponse` → browser shows "Network Error" or wrong page content.

## Session Notes
- Session: GloryEV car hiring feature (2026-06-12)
- Tables: `hirings`, `hiring_plans`
- Enums: `hiringstatus`, `pickuppreference`
- DB: `gloryev_uat` (PostgreSQL)