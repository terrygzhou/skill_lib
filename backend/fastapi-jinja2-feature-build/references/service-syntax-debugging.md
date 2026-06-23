# Service File Syntax Debugging (GloryEV)
## Session: June 7, 2026 — Garage service deployment

## Problem
API container `mvp_output-api-1` in restart loop. `docker logs` shows `SyntaxError` in service files.

## Root Cause
LLM/codegen produced systematic syntax errors across multiple service files:
- `vehicle_service.py`: Broken `db.execute()` calls (missing `(`), broken method signatures, unclosed `Decimal(` and `trims.append(`, improper `stmt = (` closing.
- `payment_service.py`: Broken method signatures, unclosed `raise HTTPException(`, broken `stmt = (` and `if (` blocks.
- `garage_service.py`: Not syntax errors, but ORM serialization — returning raw ORM objects.

## Fix Pattern
1. **Compile-check on host:** `python3 -m py_compile app/services/<file>.py`
2. **Read and analyze** — use `execute_code` to parse the file, find syntax errors
3. **Apply fixes** — patch each error:
   - Add missing `(` to `db.execute()` calls
   - Fix method signatures with `def name(params):`
   - Close unclosed `Decimal()`, `append()`, `stmt = (`
4. **Rebuild:** `docker compose build --no-cache api && docker compose up -d api`
5. **Verify:** `docker ps` → check container is healthy

## Key Learnings
- **`py_compile` is the fastest syntax check** — no imports needed, just syntax validation.
- **`docker compose build --no-cache`** is essential after syntax fixes to ensure the container has the fixed code.
- **ORM-to-dict conversion** is mandatory — Pydantic can't serialize raw ORM objects. Every service method returning ORM items must convert to plain dicts with `str()` for UUIDs and `.isoformat()` for datetimes.
- **Batch fix via `execute_code`** — When multiple files have syntax errors, use `execute_code` to read, parse, and apply fixes programmatically. This is faster than manual `patch` calls for each error.

## Files Affected
- `app/services/vehicle_service.py` — 7+ syntax errors fixed
- `app/services/payment_service.py` — 5+ syntax errors fixed
- `app/services/garage_service.py` — ORM serialization fix

## Verdict
The GloryEV codebase has a pattern of codegen-produced syntax errors. Always `py_compile` service files before container rebuild. This is a known issue with LLM-generated Python code — missing parens, broken signatures, and unclosed function calls.
