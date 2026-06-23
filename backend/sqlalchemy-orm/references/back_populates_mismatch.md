# back_populates Mismatch — Session Transcript

## Error

```
sqlalchemy.exc.InvalidRequestError: Mapper 'Mapper[Customer(customers)]' has no property 'service_bookings'.
One or more mappers failed to initialize - can't proceed with initialization of other mappers.
Triggering mapper: 'Mapper[ServiceBooking(service_bookings)]'.
```

## Root Cause

Five child models declared `back_populates` pointing to properties that didn't exist on `Customer`:

| Child Model | back_populates target | Missing on Customer? |
|---|---|---|
| ServiceBooking | `service_bookings` | YES |
| ServiceRecord | `service_records` | YES |
| ServiceFeedback | `service_feedback` | YES |
| ServiceReminder | `service_reminders` | YES |
| Invoice | `invoices` | YES |

Each caused `InvalidRequestError` because SQLAlchemy couldn't resolve the bidirectional link.

## Fix Applied to `Customer` model

```python
service_bookings = relationship("ServiceBooking", back_populates="customer", lazy="selectin")
service_records = relationship("ServiceRecord", back_populates="customer", lazy="selectin")
service_feedback = relationship("ServiceFeedback", back_populates="customer", lazy="selectin")
service_reminders = relationship("ServiceReminder", back_populates="customer", lazy="selectin")
invoices = relationship("Invoice", back_populates="customer", lazy="selectin")
```

## Debugging Cost

- 3 container rebuild cycles (30 min+)
- 3 distinct `InvalidRequestError` crashes before all relationships were added
- Container entered restart loop each time, requiring `docker compose build --no-cache` + `docker compose up -d`

## Lesson

When adding a new model that existing models already reference via `back_populates`, **always audit ALL existing models** for `back_populates` declarations pointing to the new model. Search: `grep -r "back_populates.*<ModelName>" app/models/`. If any child model declares `back_populates="prop"` on the new model, the new model MUST define `prop = relationship(...)`.
