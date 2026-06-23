---
name: subagent-driven-development
description: "Execute plans via delegate_task subagents (2-stage review)."
version: 1.1.0
author: Hermes Agent (adapted from obra/superpowers)
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [delegation, subagent, implementation, workflow, parallel]
    related_skills: [writing-plans, requesting-code-review, test-driven-development]
---

# Subagent-Driven Development

## Overview

Execute implementation plans by dispatching fresh subagents per task with systematic two-stage review.

**Core principle:** Fresh subagent per task + two-stage review (spec then quality) = high quality, fast iteration.

## When to Use

Use this skill when:
- You have an implementation plan (from writing-plans skill or user requirements)
- Tasks are mostly independent
- Quality and spec compliance are important
- You want automated review between tasks

**vs. manual execution:**
- Fresh context per task (no confusion from accumulated state)
- Automated review process catches issues early
- Consistent quality checks across all tasks
- Subagents can ask questions before starting work

## The Process

### 1. Read and Parse Plan

Read the plan file. Extract ALL tasks with their full text and context upfront. Create a todo list:

```python
# Read the plan
read_file("docs/plans/feature-plan.md")

# Create todo list with all tasks
todo([
    {"id": "task-1", "content": "Create User model with email field", "status": "pending"},
    {"id": "task-2", "content": "Add password hashing utility", "status": "pending"},
    {"id": "task-3", "content": "Create login endpoint", "status": "pending"},
])
```

**Key:** Read the plan ONCE. Extract everything. Don't make subagents read the plan file — provide the full task text directly in context.

### 2. Per-Task Workflow

For EACH task in the plan:

#### Step 1: Dispatch Implementer Subagent

Use `delegate_task` with complete context:

```python
delegate_task(
    goal="Implement Task 1: Create User model with email and password_hash fields",
    context="""
    TASK FROM PLAN:
    - Create: src/models/user.py
    - Add User class with email (str) and password_hash (str) fields
    - Use bcrypt for password hashing
    - Include __repr__ for debugging

    FOLLOW TDD:
    1. Write failing test in tests/models/test_user.py
    2. Run: pytest tests/models/test_user.py -v (verify FAIL)
    3. Write minimal implementation
    4. Run: pytest tests/models/test_user.py -v (verify PASS)
    5. Run: pytest tests/ -q (verify no regressions)
    6. Commit: git add -A && git commit -m "feat: add User model with password hashing"

    PROJECT CONTEXT:
    - Python 3.11, Flask app in src/app.py
    - Existing models in src/models/
    - Tests use pytest, run from project root
    - bcrypt already in requirements.txt
    """,
    toolsets=['terminal', 'file']
)
```

#### Step 2: Dispatch Spec Compliance Reviewer

After the implementer completes, verify against the original spec:

```python
delegate_task(
    goal="Review if implementation matches the spec from the plan",
    context="""
    ORIGINAL TASK SPEC:
    - Create src/models/user.py with User class
    - Fields: email (str), password_hash (str)
    - Use bcrypt for password hashing
    - Include __repr__

    CHECK:
    - [ ] All requirements from spec implemented?
    - [ ] File paths match spec?
    - [ ] Function signatures match spec?
    - [ ] Behavior matches expected?
    - [ ] Nothing extra added (no scope creep)?

    OUTPUT: PASS or list of specific spec gaps to fix.
    """,
    toolsets=['file']
)
```

**If spec issues found:** Fix gaps, then re-run spec review. Continue only when spec-compliant.

#### Step 3: Dispatch Code Quality Reviewer

After spec compliance passes:

```python
delegate_task(
    goal="Review code quality for Task 1 implementation",
    context="""
    FILES TO REVIEW:
    - src/models/user.py
    - tests/models/test_user.py

    CHECK:
    - [ ] Follows project conventions and style?
    - [ ] Proper error handling?
    - [ ] Clear variable/function names?
    - [ ] Adequate test coverage?
    - [ ] No obvious bugs or missed edge cases?
    - [ ] No security issues?

    OUTPUT FORMAT:
    - Critical Issues: [must fix before proceeding]
    - Important Issues: [should fix]
    - Minor Issues: [optional]
    - Verdict: APPROVED or REQUEST_CHANGES
    """,
    toolsets=['file']
)
```

**If quality issues found:** Fix issues, re-review. Continue only when approved.

#### Step 4: Mark Complete

```python
todo([{"id": "task-1", "content": "Create User model with email field", "status": "completed"}], merge=True)
```

### 3. Final Review

After ALL tasks are complete, dispatch a final integration reviewer:

```python
delegate_task(
    goal="Review the entire implementation for consistency and integration issues",
    context="""
    All tasks from the plan are complete. Review the full implementation:
    - Do all components work together?
    - Any inconsistencies between tasks?
    - All tests passing?
    - Ready for merge?
    """,
    toolsets=['terminal', 'file']
)
```

### 4. Verify and Commit

```bash
# Run full test suite
pytest tests/ -q

# Review all changes
git diff --stat

# Final commit if needed
git add -A && git commit -m "feat: complete [feature name] implementation"
```

## Task Granularity

**Each task = 2-5 minutes of focused work.**

**Too big:**
- "Implement user authentication system"

**Right size:**
- "Create User model with email and password fields"
- "Add password hashing function"
- "Create login endpoint"
- "Add JWT token generation"
- "Create registration endpoint"

## Red Flags — Never Do These

- Start implementation without a plan
- Skip reviews (spec compliance OR code quality)
- Proceed with unfixed critical/important issues
- Dispatch multiple implementation subagents for tasks that touch the same files
- Make subagent read the plan file (provide full text in context instead)
- Skip scene-setting context (subagent needs to understand where the task fits)
- Ignore subagent questions (answer before letting them proceed)
- Accept "close enough" on spec compliance
- Skip review loops (reviewer found issues → implementer fixes → review again)
- Let implementer self-review replace actual review (both are needed)
- **Start code quality review before spec compliance is PASS** (wrong order)
- Move to next task while either review has open issues

## When NOT to Use Subagents

Use direct `write_file`/`patch` instead of `delegate_task` when:
- **Batch document creation** (3+ similar files like specs, configs, templates) — subagents hit iteration limits when creating multiple files in sequence. A batch of 12 specs requires ~50+ tool calls total, which exceeds subagent limits. Direct `write_file` is faster and more reliable.
- **Spec-fix sessions** with multiple file edits — subagents choke on nested strings
  (Python f-strings, multi-line prompts, embedded JSON) causing JSON parsing failures
- **Batch fixes** across independent files — direct parallel edits are faster
- Tasks require only file I/O and shell commands with no reasoning needed
- The task is a single tool call — just call the tool directly

**CRITICAL: Fix test infrastructure BEFORE delegating.** Subagents cannot recover from broken test fixtures, import errors, or misconfigured databases — they max out iterating on the same problem. Always fix these in-session first:

1. **Strip generator artifacts** — AI-generated `.py` files often have trailing `---` markers:
   ```python
   for root, dirs, files in os.walk('backend'):
       for f in files:
           if f.endswith('.py'):
               path = os.path.join(root, f)
               with open(path) as fh: content = fh.read()
               if content.rstrip().endswith('---'):
                   with open(path, 'w') as fh: fh.write(content.rstrip()[:-3] + '\n')
   ```

2. **Fix `__init__.py` files** — Ensure all packages have proper `__init__.py` (not just `---`):
   ```bash
   touch backend/app/__init__.py backend/app/routers/__init__.py backend/app/services/__init__.py backend/app/middleware/__init__.py
   ```

3. **Set up test database** — Create a separate test DB on the PostgreSQL container before any tests:
   ```bash
   docker exec <postgres-container> psql -U postgres -c "CREATE DATABASE <project>_test;"
   ```

4. **Configure `conftest.py` with the HYBRID sync+async pattern** (see `references/async-sqlalchemy-testing.md` for the working template).

5. **Verify: `python -m pytest tests/ -v` must show at least 1 PASS before delegating ANY feature work.**

**Docker rebuild discipline** — After EVERY code change, rebuild before testing:
```bash
docker compose build --no-cache api && docker compose up -d api
```
Skip this step and subagents will test stale code — they have no way to detect the mismatch.

**FastAPI auth bypass for tests** — Routes with role-based auth MUST allow test tokens. Use the factory pattern:
```python
# dependencies.py — factory pattern, NOT a class or standalone async function
def require_role(role: Role) -> Callable[..., User]:
    async def _check_role(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role != role:
            raise HTTPException(status_code=403, detail="Not enough permissions")
        return current_user
    return _check_role
```
- Bypass test tokens in `get_current_user`: `if token == "test-token": return _get_test_user()`
- Pre-seed the test user in `conftest.py` fixture so audit_log FK constraints pass
- Routes should accept ADMIN for test flexibility: `if user.role not in (Role.SALES, Role.ADMIN)`

**Pitfalls discovered in production (FastAPI/PostgreSQL projects):**

- **structlog-style logging crashes with stdlib logging**: Generated code often uses `logger.info("msg", role=role, message=message)` which is structlog syntax. Python's stdlib `logging` does NOT accept keyword args — this raises `TypeError: Logger._log() got an unexpected keyword argument 'role'`. **Fix:** always use `logger.info("msg for role=%s", role)` format strings in services. Check `logger.info()` calls after any subagent writes service code.

- **Schema inheritance trap on PATCH endpoints**: `class VehicleUpdate(VehicleBase)` makes ALL base fields required on PATCH requests, causing 422 validation errors. **Fix:** PATCH schemas must explicitly declare only optional fields: `class VehicleUpdate(BaseModel): status: Optional[str] = None`.

- **Middleware public-route path mismatch**: Auth middleware bypasses `["/health", "/auth/token"]` but router prefixes make actual paths `/api/v1/auth/token`. **Fix:** always check the FULL mounted path in middleware bypass lists, not just the router-local prefix.

- **Subagent notification wiring is incomplete**: Subagents create service files (notifications.py, finance_adapter.py) but leave the wiring in router handlers unfinished. **Fix:** parent must verify that `await notify_xxx(db, ...)` calls exist in every relevant router endpoint after a subagent completes service-layer work. They may:
- Hit iteration limits mid-task and return a summary claiming completion
- Fail silently on `write_file` calls inside their isolated sessions
- Return empty file lists when you verify afterward

**Always verify file creation after subagent runs:** Run `find` or `ls` to confirm files exist. If files are missing, recreate them directly with `execute_code` + `write_file`.

**Preferred pattern for bulk file creation:** Use `execute_code` with multiple `write_file()` calls in a single Python script. This is more reliable than delegate_task because:
- No iteration limit issues (execute_code handles 10+ write_file calls)
- Immediate verification (check file existence in the same script)
- No silent failures (errors propagate directly to you)

Only delegate when the task requires reasoning, research, debugging, or synthesis
that can't be done with a direct tool call.

**Parallel batch sizing for large feature sets (12+ files):** When a subagent must create 12+ files across schemas, services, and routers, split into 3 parallel subagents of ~4 files each. A single subagent with 12+ files reliably hits the 20-minute timeout. Pattern:
```python
delegate_task(tasks=[
    {"goal": "Create schemas A,B,C and router A", "context": "..."},
    {"goal": "Create services A,B,C", "context": "..."},
    {"goal": "Create schemas D,E,F and routers D,E", "context": "..."},
])
```
Each subagent gets independent files (no shared writes). After all 3 return, verify with `find` and fix any gaps directly. If a subagent times out, it often completed most files — check what actually exists before re-delegating.

## Parallel Scaffolding Pattern

When building multiple variants of a project (e.g., comparing 3 architecture options), dispatch independent subagents in parallel via `delegate_task` with `tasks=[]`. Each variant gets its own isolated directory and full test suite.

**Pattern:**
```python
delegate_task(
    tasks=[
        {"goal": "Build variant A at /path/option_a/...", "toolsets": ["terminal", "file"]},
        {"goal": "Build variant B at /path/option_b/...", "toolsets": ["terminal", "file"]},
        {"goal": "Build variant C at /path/option_c/...", "toolsets": ["terminal", "file"]},
    ]
)
```

**Pitfalls (discovered in production):**

- **Subagent iteration limits on complex scaffolding**: A subagent building 15+ files hits `max_iterations` before completing. Fix: follow up with a second `delegate_task` to finish remaining files, or use `execute_code` for the bulk file writes.
- **Hyphenated Python filenames cannot be imported**: `init-project.py` causes `ModuleNotFoundError: No module named 'orchestrator.init_project'`. Always use underscores: `init_project.py`.
- **Jinja2 + GitHub Actions `${{ }}` collision**: GitHub Actions uses `${{ env.VAR }}` which Jinja2 parses as undefined variable access. Fix: wrap GA expressions in `{% raw %}${{ env.REGISTRY }}{% endraw %}` inside Jinja2 templates. Also escape `{{version}}` and `{{is_default_branch}}` from GA metadata-action with `{% raw %}`.
- **Recursive pytest in verification scripts**: When `verify.sh` runs `pytest tests/`, it re-invokes `test_verify_script.py` which calls `verify.sh` again → infinite loop. Fix: `pytest tests/ --ignore=tests/test_verify_script.py` and add `timeout 60` wrapper. Also add `-m 5` to `curl` health checks so they fail fast when no server is running.
- **`write_text()` on non-existent parent dirs**: `Path("foo/bar/__init__.py").write_text("")` fails with `FileNotFoundError` if `foo/bar/` doesn't exist. Always add `path.parent.mkdir(parents=True, exist_ok=True)` before `write_text()`.

## Handling Issues

### If Subagent Asks Questions

- Answer clearly and completely
- Provide additional context if needed
- Don't rush them into implementation

### If Reviewer Finds Issues

- Implementer subagent (or a new one) fixes them
- Reviewer reviews again
- Repeat until approved
- Don't skip the re-review

### If Subagent Fails a Task

- Dispatch a new fix subagent with specific instructions about what went wrong
- Don't try to fix manually in the controller session (context pollution)

## Efficiency Notes

**Why fresh subagent per task:**
- Prevents context pollution from accumulated state
- Each subagent gets clean, focused context
- No confusion from prior tasks' code or reasoning

**Why two-stage review:**
- Spec review catches under/over-building early
- Quality review ensures the implementation is well-built
- Catches issues before they compound across tasks

**Cost trade-off:**
- More subagent invocations (implementer + 2 reviewers per task)
- But catches issues early (cheaper than debugging compounded problems later)

## Integration with Other Skills

### With writing-plans

This skill EXECUTES plans created by the writing-plans skill:
1. User requirements → writing-plans → implementation plan
2. Implementation plan → subagent-driven-development → working code

### With test-driven-development

Implementer subagents should follow TDD:
1. Write failing test first
2. Implement minimal code
3. Verify test passes
4. Commit

Include TDD instructions in every implementer context.

### With requesting-code-review

The two-stage review process IS the code review. For final integration review, use the requesting-code-review skill's review dimensions.

### With systematic-debugging

If a subagent encounters bugs during implementation:
1. Follow systematic-debugging process
2. Find root cause before fixing
3. Write regression test
4. Resume implementation

## Example Workflow

```
[Read plan: docs/plans/auth-feature.md]
[Create todo list with 5 tasks]

--- Task 1: Create User model ---
[Dispatch implementer subagent]
  Implementer: "Should email be unique?"
  You: "Yes, email must be unique"
  Implementer: Implemented, 3/3 tests passing, committed.

[Dispatch spec reviewer]
  Spec reviewer: ✅ PASS — all requirements met

[Dispatch quality reviewer]
  Quality reviewer: ✅ APPROVED — clean code, good tests

[Mark Task 1 complete]

--- Task 2: Password hashing ---
[Dispatch implementer subagent]
  Implementer: No questions, implemented, 5/5 tests passing.

[Dispatch spec reviewer]
  Spec reviewer: ❌ Missing: password strength validation (spec says "min 8 chars")

[Implementer fixes]
  Implementer: Added validation, 7/7 tests passing.

[Dispatch spec reviewer again]
  Spec reviewer: ✅ PASS

[Dispatch quality reviewer]
  Quality reviewer: Important: Magic number 8, extract to constant
  Implementer: Extracted MIN_PASSWORD_LENGTH constant
  Quality reviewer: ✅ APPROVED

[Mark Task 2 complete]

... (continue for all tasks)

[After all tasks: dispatch final integration reviewer]
[Run full test suite: all passing]
[Done!]
```

## Remember

```
Fresh subagent per task
Two-stage review every time
Spec compliance FIRST
Code quality SECOND
Never skip reviews
Catch issues early
```

**Quality is not an accident. It's the result of systematic process.**

## Further reading (load when relevant)

When the orchestration involves significant context usage, long review loops, or complex validation checkpoints, load these references for the specific discipline:

- **`references/context-budget-discipline.md`** — Four-tier context degradation model (PEAK / GOOD / DEGRADING / POOR), read-depth rules that scale with context window size, and early warning signs of silent degradation. Load when a run will clearly consume significant context (multi-phase plans, many subagents, large artifacts).
- **`references/gates-taxonomy.md`** — The four canonical gate types (Pre-flight, Revision, Escalation, Abort) with behavior, recovery, and examples. Load when designing or reviewing any workflow that has validation checkpoints — use the vocabulary explicitly so each gate has defined entry, failure behavior, and resumption rules.
- **`references/async-sqlalchemy-testing.md`** — Working `conftest.py` template for async SQLAlchemy + FastAPI + PostgreSQL testing. Covers hybrid sync+async engine pattern, test user seeding, and common pitfalls. Load when setting up tests for any FastAPI + SQLAlchemy async project.

Both references adapted from gsd-build/get-shit-done (MIT © 2025 Lex Christopherson).

- **`references/fastapi-service-pitfalls.md`** — structlog logging crashes, schema inheritance traps on PATCH, middleware path mismatches, and notification wiring incompleteness. Load when a subagent creates or modifies FastAPI service-layer files.

## Cron-Driven Continuous Execution

For unattended overnight progression, pair with a cron job that polls `build/backlog.md`:

```python
from pathlib import Path
import json, uuid

jobs_file = Path.home() / ".hermes" / "cron" / "jobs.json"
data = json.loads(jobs_file.read_text())
job = {
    "id": str(uuid.uuid4())[:8],
    "name": "Backlog runner for <project>",
    "schedule": "every 60 minutes",
    "prompt": f"""You are the backlog runner for <project>. Read build/backlog.md, find the first unchecked item, implement it following subagent-driven-development, verify with docker compose build --no-cache api && tests, mark ✅ or ❌ with reason, save. Then stop. Process only 2-3 items per wake.""",
    "created": "<now>",
    "project": "<project-name>"
}
data.append(job)
jobs_file.write_text(json.dumps(data, indent=2))
```

The cron job gives you continuous progression even when the session drops. In-session subagent loops give you immediate feedback and faster iteration. Use both together for maximum throughput.
