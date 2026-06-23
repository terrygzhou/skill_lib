# [Project Name] Improvement Plan

**Reference:** [external repo or framework URL]
**Author:** [name]
**Date:** [YYYY-MM-DD]
**Status:** Proposed

---

## 1. Executive Summary

[What the current code does vs what the reference does. Target state. 2-3 paragraphs max.]

**Current state:** [One paragraph on what exists now, key issues.]

**Target state:** [One paragraph on what it should look like after all phases.]

---

## 2. Gap Analysis

| Principle | Reference Does | Current Code Does | Gap? |
|---|---|---|---|
| [Principle name] | [What reference enforces] | [What code actually does] | YES/NO |

---

## 3. Identified Issues

| # | File | Issue | Severity |
|---|---|---|---|
| 1 | [file:line] | [What's wrong] | Critical/High/Medium/Low |

---

## 4. Improvement Phases

### Phase 1: Fix Foundation (P0)

**Goal:** [Make pipeline runnable / fix blocking bugs]

**Tasks:**
1. [Fix X]
2. [Fix Y]

**Exit criteria:** [Code runs end-to-end without crashes]

---

### Phase 2: [Name] (P1)

**Goal:** [What this phase achieves]

**Tasks:**
1. [Task]
2. [Task]

**Exit criteria:** [How to verify phase is done]

---

[Add Phase 3+ as needed]

---

## 5. Architecture Decision

**Decision:** [What was chosen]

**Rationale:**
- [Why this path]
- [What was rejected and why]

---

## 6. Target File Structure

```
project/
├── existing_file.py          # Unchanged
├── new_file.py               # NEW: purpose
├── modified_file.py          # ENHANCED: what changed
└── dead_file.py              # CANDIDATE FOR DELETION
```

---

## 7. Priority Summary

| Priority | Phase | Effort | Impact |
|---|---|---|---|
| **P0** | Phase 1 | [time] | [impact] |
| **P1** | Phase 2 | [time] | [impact] |

**Total estimated effort:** [X-Y hours]

---

## 8. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| [Risk] | [Impact] | [How to handle] |

---

## 9. Next Steps

1. [Immediate action]
2. [Immediate action]
