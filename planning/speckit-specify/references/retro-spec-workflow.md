# Retroactive Specification Workflow

## Trigger
User wants to create specs for already-implemented features — reverse-engineering specs from codebase and design docs.

## Process

### 1. Feature Discovery

Scan these sources to identify feature boundaries:

```bash
# Design docs (feature intent)
ls design/*.md

# Code modules (feature scope)
find mvp_output/app/routers -name "*.py" | sort
find mvp_output/app/services -name "*.py" | sort
find mvp_output/app/templates -name "*.html" | sort
find mvp_output/app/models -name "*.py" | sort
```

**Cross-reference**: Each feature = router + service + template + model group. If a router exists but no template → API-only feature. If model exists but no router → planned-only.

### 2. Spec Structure (Retro Mode)

Use the standard spec template but augment with:

```markdown
# Feature: [Feature Name]

## Overview
[From design doc or reverse-engineered from code]

## Implementation Status
- [✅/⚠️/❌] Sub-feature 1
- [✅/⚠️/❌] Sub-feature 2

## User Scenarios
- As [user type], I can [action] → [result]
  - **Status**: ✅ / ⚠️ Partial / ❌ Missing
  - **Code**: `templates/xxx.html`, `routers/xxx.py`

## Functional Requirements
- FR-01: [Requirement]
  - **Status**: ✅ Implemented in `services/xxx.py::method()`
  - **Endpoint**: `GET/POST /api/v1/xxx/`

## Known Gaps
- [Gap from PRD audit or code review]

## Code References
- Router: `app/routers/xxx.py`
- Service: `app/services/xxx_service.py`
- Models: `app/models/xxx.py`
- Templates: `app/templates/xxx.html`
- Design doc: `design/xxx.md`
```

### 3. Status Markers

| Marker | Meaning |
|--------|---------|
| ✅ | Fully implemented and tested |
| ⚠️ | Partial — core works, edge cases or polish missing |
| ❌ | Not implemented — model may exist, but no UI/logic |

### 4. Pitfalls

- **Don't spec infrastructure**: Auth framework, shared DB models belong to the feature that primarily uses them.
- **Don't over-spec**: If a feature is 100% complete with no gaps, keep the spec brief.
- **Don't ignore legacy code**: Deprecated files (like `care_case_message.py`) should be noted in the spec as "Legacy/Deprecated".
- **Do include known gaps**: Pull from PRD audit. A spec without gaps gives false confidence the feature is complete.
