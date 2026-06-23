# Garage Service — SQLAlchemy Relationship Debugging

## Session: 2026-06-07 — GloryEV_CustomerApp

### Error 1: `AmbiguousForeignKeysError`

```
sqlalchemy.exc.AmbiguousForeignKeysError:
Relationship 'ServiceRecord.invoices' between 'service_records' and 'invoices'
has two foreign keys: ['service_records.user_id', 'service_records.vehicle_id']
```

**Fix**: Added `foreign_keys=[invoice_id]` to `ServiceRecord.invoice` relationship.
Added `foreign_keys=[service_record_id]` to `Invoice.service_record`.

### Error 2: `'Table' object has no attribute 'invoice_id'`

```
AttributeError: 'Table' object has no attribute 'invoice_id'
```

**Fix**: Tried `primaryjoin="service_records.invoice_id == invoices.id"` — failed because the eval namespace resolves `service_records` to a `Table` but `invoice_id` wasn't available at mapper-config time. **Resolution**: dropped `primaryjoin` entirely; `foreign_keys` alone lets SQLAlchemy auto-infer the join.

### Error 3: `Could not locate any relevant foreign key columns`

```
sqlalchemy.exc.NoForeignKeysError: Could not locate any relevant foreign key columns
```

**Fix**: Tried `column()` expressions without `foreign()`/`remote()`. Final fix: unidirectional relationship with just `foreign_keys=[invoice_id]`.

### Error 4: `type "servicecategory" does not exist`

```
asyncpg.exceptions.UndefinedObjectError: type "servicecategory" does not exist
```

**Fix**: Migration created `category` as `VARCHAR(50)` but model used `SAEnum(ServiceCategory)`. Changed model to `String(50)` to match migration.

### Final Working State

```python
# service_record.py
invoice = relationship("Invoice", foreign_keys=[invoice_id], lazy="selectin")

# invoice.py
service_record = relationship("ServiceRecord", foreign_keys=[service_record_id], lazy="selectin")
```

Both are unidirectional — no `back_populates` to avoid circular import and mapper-config issues.

### Docker Rebuild Loop

Pattern observed: every model change requires `docker compose build api` + `docker compose up api -d` + 20s wait + health check. This is the standard loop for FastAPI + Docker deployments.
