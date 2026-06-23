# NoForeignKeysError — Missing ForeignKey Annotation

## Session: Customer Care Module (June 2026)

**Error:** `sqlalchemy.exc.NoForeignKeysError: Could not determine join condition between Customer and CareCase — there are no foreign keys linking these tables.`

**Models affected:** `CareCase`, `CareEnquiry`

**Root cause:** Model columns declared as `Uuid` without `ForeignKey("customers.id")`. The `Customer` model has `relationship("CareCase", back_populates="customer")` but SQLAlchemy can't find a path between the tables.

**Fix applied:**
```python
customer_id: Mapped[uuid.UUID] = mapped_column(
    Uuid, ForeignKey("customers.id"), nullable=False, index=True
)
```

**Deployment:** `docker cp` → `docker compose restart api`

**Seed script:** `Wishlist(user_id=...)` → `Wishlist(customer_id=...)`
