# Updating Existing Features

## Decision Framework

When a change affects an existing feature, decide the approach:

| Scenario | Approach |
|----------|----------|
| **In-progress feature** (spec exists, not yet implemented) | Edit existing `spec.md` in-place. Update requirements and checklist. |
| **Shipped feature, small change** (bug fix, style tweak, minor logic) | Direct code commit — skip SpecKit. |
| **Shipped feature, substantial change** (new behavior, new components) | Create a **new** feature spec (`002-xxx`) referencing the prior one. |

## Rules

1. **Amend in-place** when the change refines already-specified behavior — same feature directory, updated spec.
2. **New feature number** when the change introduces new user-facing behavior or touches different components.
3. **Skip SpecKit** for small patches — not every change needs a spec.

## Edge Cases

### Change to a feature that was never specified

If the feature exists in code but has no spec:
- **Small change**: Direct code commit.
- **Substantial change**: Create a new feature spec that references existing code as context. The spec documents only the **delta** (what's new), not what already exists.

### Example

```
/speckit-specify "Add vehicle import from CSV to garage"
```

Creates `specs/001-vehicle-csv-import/` with:
- References existing garage feature as dependency
- Specifies only the new behavior
- Plan notes what code to extend vs. create fresh

## Pitfalls

- **Don't retroactively spec every existing feature**: SpecKit is forward-looking. Retroactive specs are for context gaps, not general documentation.
- **Don't create specs for small changes**: If you can describe the change in a PR title, it doesn't need a spec.
- **Don't merge distinct features**: Even if two changes affect the same domain, if they're independent user journeys, keep them as separate feature specs.
