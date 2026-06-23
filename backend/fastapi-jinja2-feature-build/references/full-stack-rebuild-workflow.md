# Full-Stack Rebuild Workflow

> Discovered: 2026-06-20, glory_customer_app rebuild session

## When to Use

Rebuilding an existing FastAPI + Jinja2 project with new features, models, and test coverage while maintaining API contract compatibility.

## Workflow

### Phase 1: Prepare
```
1. Backup: cp -r project/ project_backup/
2. Read all existing models, schemas, routers
3. Read loop_engineering PRD (if available)
4. Create implementation plan (writing-plans skill)
```

### Phase 2: Models (Batch 1)
- Dispatch ONE subagent to create ALL new SQLAlchemy models
- Use `PG_UUID(as_uuid=True)` for UUID columns — NOT `String(36)`
- Use `Integer` for foreign keys to integer-backed tables (vehicle.id, dealership.id)
- Add `PG_UUID` import: `from sqlalchemy.dialects.postgresql import UUID as PG_UUID`
- Verify: `python3 -c "from app.models import *"`

### Phase 3: Schemas + Services + Routers (Parallel Batches)
Split into 3 parallel subagents (~4 files each):
- **Batch A:** Customer profile, notifications, reviews (schemas + services + routers)
- **Batch B:** Trade-in, payment, delivery (schemas + services + routers)
- **Batch C:** Service records, hire, membership, rewards, support (schemas + services + routers)

Each subagent writes 4-6 files max. Never give one subagent 12+ files — it will time out.

### Phase 4: Wire into main.py
- Import all new routers in `routers/__init__.py`
- Register in `main.py` with correct prefixes
- **CRITICAL:** Order routes — literal paths (`/available`) before parameterized (`/{id}`)

### Phase 5: Template Layer
- Create Jinja2 templates extending `base.html`
- Wire page routes in `main.py`
- Add nav links

### Phase 6: Test Layer
- Create test files for each new feature
- Fix test infrastructure FIRST (conftest.py, seed data)
- Run: `docker exec <container> python3 -m pytest tests/ -v --tb=short`

### Phase 7: Iterate (Fix Loop)
```
Rebuild → Test → Fix failures → Rebuild → Repeat
- Always: docker compose build --no-cache api
- Docker cp for quick file swaps: docker cp file.py container:/app/path/
- Common fix categories:
  a. UUID vs String type mismatch (PG_UUID fix)
  b. Schema UUID vs str mismatch (add UUID import, change id: str → id: UUID)
  c. Route ordering (literal before parameterized)
  d. Header(None) for auth injection
  e. Function signature mismatches (router→service param count)
```

## Key Rules

1. **Docker rebuild is mandatory** after ANY code change — `docker compose build --no-cache api`
2. **Use `docker cp`** for quick test file updates without full rebuild
3. **`execute_code` cannot reach Docker** — use `terminal` for docker commands
4. **Subagent timeouts are normal** on large batches — check what was actually created, it often completed most files
5. **Pydantic v2 rejects empty strings** for date/datetime fields — use `None` or valid date
6. **`str(None)` produces `"None"`** — never use `str(field)` on optional fields
7. **Test `Header(None)` auth injection** — plain `None` doesn't read HTTP headers

## Verification

After rebuild:
```bash
# Count coverage
find app/models -name '*.py' ! -name '__init__.py' | wc -l    # models
find app/schemas -name '*.py' ! -name '__init__.py' | wc -l   # schemas
find app/services -name '*.py' ! -name '__init__.py' | wc -l  # services
find app/routers -name '*.py' ! -name '__init__.py' | wc -l   # routers
find app/templates -name '*.html' | wc -l                     # templates
find tests -name '*.py' ! -name '__init__.py' ! -name 'conftest.py' | wc -l  # tests

# Run tests
docker exec <container> python3 -m pytest tests/ -v --tb=line

# Verify all imports
python3 -c "from app.models import *; from app.schemas import *; from app.services import *; from app.routers import *; print('OK')"
```
