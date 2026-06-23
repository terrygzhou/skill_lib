---
name: prd-audit
description: Audit product requirements (PRD) against implemented codebase — feature-by-feature gap analysis, screen inventory reconciliation, implementation status reporting.
version: 1.0.0
tags: [prd, audit, requirements, gap-analysis, product-management]
---

# PRD Audit — Requirements vs Codebase

## When to Use

- Codebase has grown beyond the original PRD scope
- User asks "review the PRD against the current codebase" or "what's missing from the spec"
- Pre-launch readiness assessment
- Roadmap planning — need accurate implementation status
- Onboarding new team members to the project

---

## Audit Workflow

### Step 1: Gather Codebase Inventory

```bash
# List all production artifacts
ls app/models/*.py | grep -v __pycache__  # models
ls app/routers/*.py | grep -v __pycache__  # routers
ls app/templates/*.html  # templates
ls app/services/*.py | grep -v __pycache__  # services
```

### Step 2: Read the PRD

Read `prd.md` and `prd_summary.md` fully. Note:
- Total user stories and features
- Screen inventory count
- MVP vs Phase 2 classification
- Out-of-scope items

### Step 3: Feature-by-Feature Mapping

For **each PRD feature**, check:

| Check | Method |
|-------|--------|
| Template exists? | `ls app/templates/*.html` for matching screen |
| Router endpoint? | `grep "@router" app/routers/*.py` for matching route |
| Model exists? | `ls app/models/*.py` for matching entity |
| Service logic? | `ls app/services/*.py` for matching business logic |
| Seed data? | Check `seed_all.py` for test data |

### Step 4: Score Each Feature

| Status | Symbol | Meaning |
|--------|--------|---------|
| ✅ Fully implemented | Feature complete |
| ⚠️ Partially implemented | Core works, missing UX polish |
| ❌ Not implemented | Feature absent |
| ⏸️ Correctly deferred | Phase 2 per PRD |
| ➕ Beyond PRD | Implemented but not specified |

### Step 5: Screen Inventory Reconciliation

Compare PRD screen list (typically 28-34 screens) against actual templates. Mark each:
- ✅ Implemented (template exists)
- ⚠️ Partial (template exists but incomplete)
- ❌ Missing (no template)
- ⏸️ Deferred (Phase 2 per PRD)

### Step 6: Generate Audit Report

Structure the audit report (`design/prd_audit.md`):

```markdown
# PRD Audit — Codebase vs Product Requirements

**Date:** YYYY-MM-DD
**PRD Version:** X.X
**Status:** Comprehensive review with implementation mapping

## Executive Summary
| Category | PRD Features | Implemented | Gap |
|----------|-------------|-------------|-----|
| US-N: ... | N | M | N-M |

## Detailed Feature Audit (per User Story)
## Screen Inventory Audit
## Model Audit
## Critical Gaps (P0/P1/P2 prioritized)
## Recommendations for PRD Update
## File Inventory Summary
```

## Step 6: Live UAT Validation (MANDATORY before final report)

**Always test the running application in a browser before producing the final audit report.** Static code review alone is insufficient — endpoints may look correct in code but return 500 errors at runtime, templates may have JS errors that silently break UI, and data may not render as expected.

UAT checklist:
1. `browser_navigate` to each screen mentioned in the spec/PRD
2. `browser_vision` with `annotate=true` to visually verify layout
3. Test every filter, dropdown, button, form the spec mentions
4. `curl` every API endpoint — check for 200 vs 500 vs 404
5. `browser_console` to check for JS errors
6. Verify data fidelity (images load, prices correct, no broken links)
7. Look for empty DOM containers (wireframe exists but JS never populates)

**Produce a 3-tier report:**
- **PASS** ✅ — requirement verified working end-to-end in browser
- **FAIL** ❌ — code exists but broken (500 errors, JS crashes, wrong data)
- **MISSING** ⚠️ — no frontend UI, no backend endpoint, or both

See `references/spec-vs-code-uat-gap-analysis.md` for the full UAT checklist.

---

## Update Patterns

### Adding Missing Features to PRD

When features exist in code but not in PRD (e.g., hiring, membership, customer care):

1. **Create new User Story section** — number sequentially after existing stories
2. **Include standard structure:**
   - User story format: *"As a [persona], I want [action], so that [benefit]"*
   - Feature bullet list with specific implementation details
   - Reference actual templates, models, and endpoints
3. **Update "Out of Scope" section** — mark items as "✅ IMPLEMENTED" when they've been built
4. **Update change log** — add version entry with date and description
5. **Update PRD summary** — reflect new user story count and screen totals

### Updating Out-of-Scope Items

When a "Phase 2" feature was actually implemented:
```python
# In PRD markdown
content = content.replace(
    "| **Loyalty / rewards program** | Post-launch growth feature |",
    "| **Loyalty / rewards program** | ✅ IMPLEMENTED — 5-tier system with points and rewards (US-8) |"
)
```

---

## Common Audit Findings

### Feature Categories Typically Missing from PRD
- **Car hiring/rental** — Often not in initial spec but valuable MVP differentiator
- **Membership/loyalty program** — Listed as "out of scope" but frequently implemented
- **Customer care portal** — FAQs, case management, enquiries
- **Wishlist** — Model exists, UI missing

### Typical MVP Completion Rates
- **50-65%** is common for a "MVP that's working" — core flows complete, polish missing
- Delivery/handover flows are frequently the biggest gap (US-5)
- Finance calculators and warranty info screens are common missing pieces

---

## File Conventions

| File | Purpose |
|------|---------|
| `design/prd_audit.md` | Detailed audit report with all findings |
| `prd.md` | Main PRD (update with missing features) |
| `prd_summary.md` | Condensed version for quick reference |

---

## Pitfalls

1. **Counting features without verifying implementation** — always check the actual template/router/model exists before marking ✅
2. **Missing "beyond PRD" features** — codebase often has features not in the spec; these should be added, not ignored
3. **Over-reporting Phase 2 items as gaps** — features marked Phase 2 in the PRD are intentionally deferred
4. **Not updating the PRD itself** — audit is useless if the PRD isn't updated to reflect new features
5. **Screen inventory without template verification** — don't assume a screen exists because the PRD says it should
