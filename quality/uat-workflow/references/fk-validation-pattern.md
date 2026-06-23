## FK Integrity Validation Pattern

**When to use:** After seeding or migration, verify all relationships are intact before browser UAT.

### Script Structure
```python
import asyncio
from sqlalchemy import text
from app.database import async_session_factory

checks = [
    ("label", "SELECT count(*) FROM child c LEFT JOIN parent p ON p.id = c.parent_id WHERE p.id IS NULL"),
    # Nullable FKs — check orphans among non-null values:
    ("nullable_fk", "SELECT count(*) FROM child WHERE fk IS NOT NULL AND NOT EXISTS (SELECT 1 FROM parent WHERE id = child.fk)"),
]

async def check(label, query):
    async with async_session_factory() as session:
        result = await session.execute(text(query))
        return result.scalar()

async def main():
    for label, query in checks:
        orphaned = await check(label, query)
        print(f"{'✗' if orphaned else '✓'} {label}: {orphaned or 0} orphan(s)")

if __name__ == "__main__":
    asyncio.run(main())
```

### Key Rules
- Non-nullable FKs: `LEFT JOIN ... WHERE parent.id IS NULL`
- Nullable FKs: `WHERE fk IS NOT NULL AND NOT EXISTS (...)` — only check non-null values
- Use `async_session_factory()` from app config (not hardcoded DSN)
- Deploy via `docker cp` + `docker exec ... python script.py`
- Zero orphans = clean seed state

### Common Pitfalls
- Column name mismatches (`customer.user_id` vs `user.customer_id`) — check actual schema
- Missing table prefixes (e.g., `customer_cases` vs `cases`)
- Calling undefined helper functions that don't exist in session scope
- Forgetting to handle async context properly
