# Schema Simplification: Inline Messages Pattern

## Problem

A parent entity (`CareCase`) had a separate child table (`CareCaseMessage`) for messages. This required a second table, migration, model, and complex join queries.

## Solution: Inline JSONB Array

Merge the child entity into the parent as a `JSONB` column:

```python
class CareCase(Base):
    messages: Mapped[list[dict]] = mapped_column(
        JSONB, default=list
    )
```

## Implementation Steps

1. **Add column** — `ALTER TABLE customer_cases ADD COLUMN messages JSONB DEFAULT '[]'::jsonb;`
2. **Remove child model** — Delete `care_case_message.py` from both host and container.
3. **Update `__init__.py`** — Remove `CareCaseMessage` import.
4. **Update service** — `create_case()` builds messages list inline:
   ```python
   case = CareCase(
       customer_id=UUID(customer_id),
       subject=data.subject,
       type=data.type,
       status=CaseStatus.OPEN,
       messages=[{"role": "customer", "text": data.description, "created_at": now.isoformat()}]
   )
   ```
5. **Update router** — `CaseResponse` schema includes `messages: list[dict]`.
6. **Remove file from container** — `docker exec <container> rm /app/app/models/care_case_message.py`

## Benefits

- **One table** instead of two — no FK joins needed for simple messaging
- **Atomic reads** — all message history loaded with the parent record
- **Simpler schema** — fewer migrations, models, and endpoints
- **Better performance** — single query instead of join

## When to Use

- Child entities with **append-only** patterns (chat history, audit logs, change history)
- Parent-child where the child has **no independent lifecycle**
- Message counts per parent are **small** (<100 messages)
- No need for **paginated** or **searchable** child queries

## When NOT to Use

- Large message volumes (>100) — consider keeping separate table with pagination
- Need for full-text search on messages
- Child entities that need independent CRUD operations
- Need for real-time streaming updates per message

## Container Deployment Gotcha

After removing the child model file from the host, it still exists in the container. Must explicitly remove it:

```bash
docker exec <api_container> rm /app/app/models/care_case_message.py
```

And ensure `__init__.py` no longer imports it. Restart the container after removal.

## Seed Script Alignment

Seed data for cases with inline messages:

```python
case = CareCase(
    id=uuid.uuid4(),
    customer_id=customer.id,
    subject="Charging port light blinking",
    type="technical",
    status=CaseStatus.OPEN,
    priority=CasePriority.HIGH,
    messages=[
        {"role": "customer", "text": "Charging port light blinking red", "created_at": now.isoformat()},
        {"role": "agent", "text": "Please restart the vehicle and check again", "created_at": now.isoformat()},
    ]
)
```

## Session Context

This pattern was applied to the Customer Care module (support cases). The `CareCaseMessage` table was absorbed into `CareCase.messages` as a JSONB array. The `customer_case_messages` table remains in the DB as an orphan but is no longer referenced by any model. Can be dropped when convenient:

```sql
DROP TABLE IF EXISTS customer_case_messages;
```
