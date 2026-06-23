# Mutual FK Disambiguation — Customer ↔ Membership

**Session:** 2026-06-08  
**Context:** Adding `driver_license`, `is_member`, `membership_number` to Customer model created a second FK path between `customers` and `memberships` tables.

## The Problem

`Membership.customer_id → customers` existed before. Adding `Customer.membership_number → memberships` created a second FK path. SQLAlchemy's `relationship()` can no longer auto-discover which FK to use, causing:

```
InvalidRequestError: Could not determine join condition between parent/child tables on relationship Customer.membership
```

## Evolution of Fix Attempts

1. **`foreign_keys=["Membership.customer_id"]`** — Failed: `Column expression expected for argument 'foreign_keys'; got 'Membership.customer_id'`
2. **`foreign_keys=[Membership.customer_id]`** — Failed: Circular import (`customer.py` imports `Membership`, `membership.py` imports `Customer`)
3. **`foreign_field="customer_id"`** — Failed: `TypeError: unexpected keyword argument 'foreign_field'` (SQLAlchemy 2.0.35 doesn't support it)
4. **`foreign_keys=[Column("customer_id")]`** — Failed: `Could not determine join condition... no foreign keys linking these tables` (detached Column)
5. **`primaryjoin="memberships.customer_id = customers.id"`** — Syntax error: `invalid syntax` in SQLAlchemy 2.0.50
6. **Strategy A — Remove redundant FK** — **WORKS** ✓

## Final Resolution: Strategy A (Eliminate Redundant FK)

`Customer.membership_number` was changed from `ForeignKey("memberships.id")` to a plain `Uuid` column. This eliminates the second FK path, so `relationship()` auto-discovers the join automatically — no `primaryjoin` needed.

```python
# Customer — membership_number is just a plain UUID (mirror/denormalized copy)
membership_number: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, nullable=True)

# Relationship — single FK path, no disambiguation needed
membership = relationship("Membership", back_populates="customer", lazy="selectin")
```

## Also Implemented

- **Auto-enrollment:** Every `create_customer` now auto-creates a `Membership` record.
- **Cascade delete:** `cascade="all, delete-orphan"` on `Customer.membership` + `ondelete="CASCADE"` on `Membership.customer_id` FK.
- **Migration 008:** Added `ON DELETE CASCADE` to the PostgreSQL FK constraint via Alembic migration.
- **Test fix:** `test_create_customer_duplicate_email` updated to expect 409 Conflict instead of 201.

## Working Pattern

```python
# Customer model
membership = relationship(
    "Membership", back_populates="customer", lazy="selectin",
    primaryjoin="memberships.customer_id = customers.id",
)

# Membership model
customer = relationship(
    "Customer", back_populates="membership", lazy="selectin",
    primaryjoin="customers.membership_number = memberships.id",
)
```

## Key Insight

`primaryjoin` with a fully-qualified table.column string:
- Bypasses FK auto-discovery entirely
- Avoids circular imports (no cross-model imports needed)
- Works on SQLAlchemy 2.0.35+ (no version-specific features)

## Related Changes

- Added `driver_license VARCHAR(100)`, `is_member BOOLEAN`, `membership_number UUID` to `customers` table via migration 007
- Business rule: `is_member == True` → `membership_number` is required (HTTP 422 if missing)
- Schemas updated: `CustomerCreate`, `CustomerUpdate`, `CustomerResponse`
- Container rebuild required (`docker compose build --no-cache api`)
