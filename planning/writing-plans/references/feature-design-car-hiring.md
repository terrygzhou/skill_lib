# Feature Design Reference: Car Hiring (Glory EV)

## Reference UX: carbar.com.au

**Explore:** `https://www.carbar.com.au/cars/subscribe`
**Detail:** `/cars/subscribe/{make}/{model}/{year-type-id}`
**SPA navigation:** JS intercepts clicks; use `browser_console` with `Array.from(document.querySelectorAll('a')).map(a => a.href)` to extract raw URLs instead of clicking.

### Key UX patterns
- Browse: sidebar filters (EV, location, price, make/model, body type) + card grid
- Detail: gallery, specs grid, plan selector, all-inclusive bundle
- CTA: "Subscribe" button triggers plan selection

### Pricing model
- Weekly rate + upfront fee (4 weeks advance)
- Two plan types: standard flexible vs 12-month minimum term
- All-inclusive: insurance, registration, roadside, servicing

---

## Data Model Patterns

### SQLAlchemy Model Conventions (FastAPI + Jinja2 SSR)
```python
from sqlalchemy import (
    Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, Integer,
    Numeric, String, Text, Uuid, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class MyModel(Base):
    __tablename__ = "my_table"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # FK with index
    parent_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("parents.id"), nullable=False, index=True)
    # Enum with proper DB types
    status: Mapped[MyStatus] = mapped_column(
        SAEnum(MyStatus, values_callable=lambda e: [v.value for v in e]),
        nullable=False, default=MyStatus.DEFAULT,
    )
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
```

### Cascade Patterns
```python
# Parent relationship (cascade on children)
class Parent(Base):
    children: Mapped[list["Child"]] = relationship(
        "Child", back_populates="parent", cascade="all, delete-orphan",
    )

# Child relationship (no cascade)
class Child(Base):
    parent: Mapped["Parent"] = relationship("Parent", back_populates="children")

# Bidirectional patch (at module bottom, after both classes defined)
from app.models.existing import Existing  # noqa: E402
Existing.new_children = relationship(
    "NewChild", back_populates="existing_parent", cascade="all, delete-orphan",
)
```

---

## Design Decisions

### Why Separate HiringPayment vs Payment?
- `Payment` is Order-scoped (purchase lifecycle)
- `HiringPayment` has different lifecycle: authorized → paid → refunded → partially_refunded
- Polymorphic FKs to `Payment` would be messy
- Separate model avoids coupling to Order/Payment relationship

### Why Separate HiringDocument vs Document?
- `Document` tracks user files (type + file_path)
- `HiringDocument` needs: verification_status, issuing_country, expiry_date, rejection_reason
- Different purpose: ID verification vs file storage

### Snapshot Pricing Pattern
All pricing on `Hiring` is immutable — calculated once at application:
- `plan_weekly_rate`, `membership_discount_pct`, `discounted_weekly_rate`
- `total_rental_cost`, `upfront_fee`, `deposit_amount`, `total_payable_today`
- `HiringPlan` template can change independently without affecting existing hirings
- Prevents disputes: "Why did my rate change mid-rental?"

### Status Lifecycle
```
pending → under_review → approved → paid → active
→ returned → completed
→ cancelled (any pre-active)
→ declined (any pre-active)
```

### Pricing Engine
```
plan_weekly_rate (e.g. $180.00)
  ├─ membership_discount (e.g. Gold = 10% → -$18.00)
  │   └─ discounted_weekly_rate ($162.00)
  ├─ duration_weeks (e.g. 4.0)
  │   └─ total_rental_cost = discounted_weekly_rate × duration_weeks ($648.00)
  ├─ upfront_fee (e.g. $65.00)
  ├─ deposit_amount (e.g. $1,470.00)
  └─ total_payable_today = rental + upfront + deposit ($2,183.00)
```

### Vehicle Assignment Pattern
- `HiringItem` links to specific `VehicleUnit` (not `Vehicle`)
- Records km/battery at pickup and return
- Supports vehicle swap during rental (multiple items, only one primary)
- `VehicleUnitStatus` needs `HIRED` and `HIRED_RETURNED` values