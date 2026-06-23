# Batch Spec Creation — Session Notes

**Session**: 2026-06-13, GloryEV SpecKit retroactive specing
**Context**: User had 12 features identified; requested all 12 specs created in one batch.

## Approach

1. Loaded `speckit-specify` skill and retro-spec workflow
2. Attempted subagent delegation (3 workers × 4 specs each) — **FAILED**: subagents hit iteration limits
3. Switched to direct `write_file` approach — **SUCCEEDED**: all 12 specs created in ~8 minutes

## Files Created

Each feature got:
- `specs/NNN-feature-name/spec.md` — full spec (context, user stories, FRs, status, API, data model, gaps, artifacts)
- `specs/NNN-feature-name/checklists/requirements.md` — FR validation checklist

Total: 24 files, ~70KB total content.

## Key Learnings

### Subagent Limitations
- 3 subagents × 4 specs each → each subagent hit 30-call limit after 2-3 specs
- Subagents spent calls reading design docs, not writing output
- Result: only 1 spec completed before all 3 subagents exhausted iterations

### Direct write_file is Better for Batch
- Each spec = 1 write_file call (~150 lines of Markdown)
- Each checklist = 1 write_file call (~30 lines)
- Total tool calls: ~32 for 12 features (12 specs + 12 checklists + overhead)
- Total time: ~8 minutes vs 30+ minutes with subagent retries

### Spec Structure (Proven Pattern)

```
specs/NNN-feature-name/
├── spec.md                    # Full feature spec
│   ├── Context                # 1-2 paragraphs from design docs
│   ├── User Stories          # 3-6 stories with acceptance criteria
│   ├── Functional Requirements  # Table: ID | Requirement | Priority | Status
│   ├── Implementation Status   # Table: Component | Status | Notes
│   ├── API Endpoints        # Table: Method | Endpoint | Auth | Description
│   ├── Data Model           # Entities with fields
│   ├── Success Criteria     # Measurable + qualitative
│   ├── Edge Cases          # Boundary conditions
│   ├── Known Gaps         # From PRD audit
│   ├── Out of Scope       # What this does NOT do
│   └── Implementation Artifacts  # File references
└── checklists/
    └── requirements.md      # FR validation table
```

### Status Markers

| Marker | Meaning |
|--------|---------|
| ✅ | Fully implemented |
| ⚠️ | Partial — core works, edge cases missing |
| ❌ | Not implemented — may have model only |

## Commit Strategy

```bash
git add specs/
git commit -m "spec: retroactive specs for all N features (NNN-NNN)

Create spec.md + checklists/requirements.md for each feature:
- NNN-feature-1
- NNN-feature-2
...

Each spec includes:
- Context, user stories, functional requirements
- Implementation status (✅/⚠️/❌)
- Known gaps from PRD audit
- Implementation artifacts mapping to code
"
```

## When to Use This Pattern

- Legacy codebase without specs (post-mortem documentation)
- Feature inventory already identified (design docs scanned)
- Need all specs created at once (onboarding, audit, compliance)
- Team wants requirement→code trace established

## When NOT to Use

- Features are still being designed (use forward-looking speckit workflow)
- Only 1-2 features (direct write_file is fine, no need for batch pattern)
- Codebase is actively changing (specs will become stale quickly)
