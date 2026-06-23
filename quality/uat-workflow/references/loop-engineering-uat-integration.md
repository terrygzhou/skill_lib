# loop_engineering UAT Integration

## Critical Bug Fixed (2026-06-20)

`graph/nodes/verify.py` had a hardcoded `uat_pass = 0.95` that:
1. Never actually measured UAT results
2. Never triggered the BUILD loop-back (edges.py routes to BUILD when `uat_pass_rate < 0.95`)
3. Made every project appear to pass verification regardless of actual failures

### Fix Applied

**Before (broken):**
```python
# Hardcoded — never loops back to BUILD
uat_pass = 0.95
state["metrics"] = state["metrics"].model_copy(update={
    "uat_pass_rate": uat_pass,
})
```

**After (fixed):**
```python
# Defaults to 0.0 (fail until proven)
uat_pass = 0.0

# Run actual UAT via uat-workflow skill
result = invoke_skill(uat_skill["content"], task, ...)

# Parse actual pass rate from results
uat_pass = _parse_uat_pass_rate(result)
```

Added `_parse_uat_pass_rate()` function that:
- Parses explicit PASS/FAIL verdicts from UAT output
- Counts HTTP status codes (200 vs 4xx/5xx)
- Handles "X passed / Y failed" patterns
- Defaults to 0.5 if unparseable (conservative)

### Task Prompt Template

The UAT task passed to the skill must include explicit browser testing steps:
```
Steps:
1. Docker rebuild + health check
2. Pre-UAT bulk API sweep (curl all routes)
3. Template completeness check (cross-check get_template calls vs files)
4. Automated pytest test run (if tests/ exists)
5. Browser-level page walkthrough (navigate each page, snapshot, check console)
6. Report: PASS/FAIL verdict with per-page results
```

### Edge Routing (unchanged — already correct)

`graph/edges.py` already has:
```python
if state["metrics"].uat_pass_rate < 0.95:
    return "BUILD"  # Loop back for fixes
return "SHIP"
```

The fix makes this routing actually work by providing a real pass rate.

### Verify.py File Location

`~/workspace/projects/loop_engineering/graph/nodes/verify.py`
