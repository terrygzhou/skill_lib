# Async SQLAlchemy + FastAPI Testing with PostgreSQL

## The Problem

- SQLAlchemy async engine (`asyncpg`) cannot do DDL (`create_all`/`drop_all`) — it errors on schema creation
- `Connection.run_sync()` cannot do ORM operations (`add`/`commit`) — only raw SQL
- Tests need a pre-seeded test user for FK constraints (e.g., `audit_log.created_by`)

## The Solution: Hybrid Sync+Async Conftest

```python
import pytest
import asyncio
import uuid
from datetime import datetime, timezone
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from app.database import Base, get_db
from app.main import app
from app.models import User
from app.config import Role

# Async URL for test operations (requires asyncpg driver)
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:***@localhost:32770/test_db"
# Sync URL for DDL and seeding (requires psycopg2)
TEST_DATABASE_SYNC_URL = "postgresql://postgres:***@localhost:32770/test_db"

TEST_USER_UUID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def engine():
    # 1. Sync engine for DDL
    sync_eng = create_engine(TEST_DATABASE_SYNC_URL)
    Base.metadata.create_all(sync_eng)

    # 2. Sync session to seed test user (FK constraint for audit_log)
    with Session(sync_eng) as sess:
        sess.add(User(
            id=TEST_USER_UUID,
            entra_id="test-entra-id",
            email="test@example.com",
            role=Role.ADMIN,
            created_at=datetime.now(timezone.utc),
        ))
        sess.commit()

    # 3. Async engine for all test operations
    eng = create_async_engine(TEST_DATABASE_URL)
    yield eng

    # 4. Teardown: drop all tables, dispose both engines
    Base.metadata.drop_all(sync_eng)
    sync_eng.dispose()
    await eng.dispose()


@pytest.fixture
async def db_session(engine):
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
        await session.rollback()  # roll back after each test for isolation


@pytest.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
```

## Required Dependencies

```text
asyncpg==0.29.0      # async PostgreSQL driver
psycopg2-binary==2.9.9  # sync driver for DDL/seeding (tests only)
pytest-asyncio==0.21.1  # asyncio test support
```

## pytest.ini

```ini
[pytest]
asyncio_mode = auto
```

## Test Pattern

```python
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_vehicle(client: AsyncClient, db_session):
    vehicle_data = {
        "vin": "1HGCM82633A004352",
        "make": "Tesla",
        "model": "Model 3",
        "year": 2024,
        "status": "floorplan",
    }
    headers = {"Authorization": "Bearer test-token"}
    response = await client.post("/api/v1/vehicles/", json=vehicle_data, headers=headers)
    assert response.status_code == 201
```

## Pitfalls

1. **`AsyncSession(sync_engine)` fails** — use `Session(sync_engine)` from `sqlalchemy.orm`
2. **`Connection.run_sync(lambda c: c.add(obj))` fails** — Connection has no `.add()`, use `Session` instead
3. **`require_role` as `async def` at module level** — FastAPI calls it during import, gets a coroutine object. Must be a factory function returning an async inner function.
4. **Test user must be pre-seeded** — audit_log FK references `users.id`, so the test user UUID must exist before any endpoint that creates audit logs can run.
5. **`scope="session"` on engine** — reuse the same engine across all tests in a session for speed. Each test gets its own session with rollback.
